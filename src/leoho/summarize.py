"""Metric tables with 95 % bootstrap CIs, paired bootstrap of RL vs the best baseline, gap closed.

Reads results/eval/episodes_{rules,rl}.parquet and results/eval/val_selection.json; writes results/tables/.
RL is reported per condition as the mean over the 5 main seeds (per episode), with the spread across seeds.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from .config import RESULTS, ROOT, load_config

EV = RESULTS / "eval"
TB = RESULTS / "tables"
METRICS = ["reward", "ho_per_h", "forced_per_h", "outage_s_per_h", "mean_mbps", "p5_mbps", "mean_snr_db",
           "dop_jump_khz"]


def boot_ci(x, n=2000, seed=0):
    x = np.asarray(x, float)
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return np.nan, np.nan, np.nan
    rng = np.random.default_rng(seed)
    m = rng.choice(x, (n, len(x))).mean(1)
    return float(x.mean()), float(np.percentile(m, 2.5)), float(np.percentile(m, 97.5))


def load_all():
    rules = pd.read_parquet(EV / "episodes_rules.parquet")
    rl = pd.read_parquet(EV / "episodes_rl.parquet") if (EV / "episodes_rl.parquet").exists() else pd.DataFrame()
    sel = json.loads((EV / "val_selection.json").read_text())
    return rules, rl, sel


def rl_main(rl, cond, set_name, w_ho, variant=""):
    """Per-episode mean over the seeds of one variant at the main w_ho; plus per-seed means."""
    d = rl[(rl.cond == cond) & (rl.set == set_name) & (rl.w_ho == w_ho)
           & rl.policy.str.fullmatch(rf"{'geom' if cond == 'geom' else 'load'}_who{w_ho:g}{variant}_seed\d+")]
    if d.empty:
        return None, None
    per_ep = d.groupby("ep")[METRICS].mean()
    per_seed = d.groupby("policy")[METRICS].mean()
    return per_ep, per_seed


def main():
    cfg = load_config()
    w_main = cfg["env"]["reward"]["w_ho"]
    nb = cfg["eval"]["bootstrap"]
    rules, rl, sel = load_all()
    TB.mkdir(parents=True, exist_ok=True)
    out, md = {}, []
    for cond in sorted(rules.cond.unique(), key=lambda c: ("geom", "load").index(c) if c in ("geom", "load") else 9):
        best = sel[cond]["best"]
        fam_best = sel[cond]["per_family"]
        for set_name in sorted(rules.set.unique()):
            r = rules[(rules.cond == cond) & (rules.set == set_name)]
            pols = {"Optimum": r[r.policy == "Optimum"].set_index("ep")}
            for fam, p in fam_best.items():
                pols[f"{p}"] = r[r.policy == p].set_index("ep")
            rl_ep, rl_seed = rl_main(rl, cond, set_name, w_main) if not rl.empty else (None, None)
            if rl_ep is not None:
                pols[f"RL (MaskablePPO, {len(rl_seed)} seeds)"] = rl_ep
            bc_ep, bc_seed = rl_main(rl, cond, set_name, w_main, "_bc") if not rl.empty else (None, None)
            if bc_ep is not None:
                pols[f"RL BC+PPO variant ({len(bc_seed)} seeds)"] = bc_ep
            rows = []
            for name, d in pols.items():
                row = {"policy": name}
                for m in METRICS:
                    mu, lo, hi = boot_ci(d[m], nb)
                    row[m] = mu
                    row[m + "_lo"], row[m + "_hi"] = lo, hi
                rows.append(row)
            tab = pd.DataFrame(rows)
            key = f"{cond}/{set_name}"
            res = {"table": tab.to_dict("records"), "best_baseline": best}
            if rl_ep is not None:
                b = pols[best]["reward"]
                o = pols["Optimum"]["reward"]
                diff = (rl_ep["reward"] - b).to_numpy()
                mu, lo, hi = boot_ci(diff, nb, seed=1)
                gap = (rl_ep["reward"].mean() - b.mean()) / max(o.mean() - b.mean(), 1e-9)
                rng = np.random.default_rng(2)
                idx = rng.integers(0, len(b), (nb, len(b)))
                rv, bv, ov = rl_ep["reward"].to_numpy(), b.to_numpy(), o.to_numpy()
                gaps = (rv[idx].mean(1) - bv[idx].mean(1)) / np.maximum(ov[idx].mean(1) - bv[idx].mean(1), 1e-9)
                res |= {"rl_minus_best_reward": [mu, lo, hi],
                        "gap_closed_pct": [100 * gap, 100 * np.percentile(gaps, 2.5), 100 * np.percentile(gaps, 97.5)],
                        "rl_seed_reward_mean_sd": [float(rl_seed["reward"].mean()), float(rl_seed["reward"].std())],
                        "rl_seed_rewards": rl_seed["reward"].round(3).to_dict()}
                for m in ("ho_per_h", "mean_mbps", "p5_mbps"):
                    dm = (rl_ep[m] - pols[best][m]).to_numpy()
                    res[f"rl_minus_best_{m}"] = list(boot_ci(dm, nb, seed=3))
            out[key] = res
            md.append(f"\n### {cond} / {set_name}  (best baseline on validation: {best})\n")
            md.append("| Policy | Reward | HO/h | forced HO/h | Outage s/h | Mean Mbit/s | p5 Mbit/s | SNR dB | Doppler jump kHz |")
            md.append("|---|---|---|---|---|---|---|---|---|")
            for row in rows:
                f = lambda m, p=1: f"{row[m]:.{p}f} [{row[m + '_lo']:.{p}f}, {row[m + '_hi']:.{p}f}]"  # noqa: E731
                md.append(f"| {row['policy']} | {f('reward')} | {f('ho_per_h')} | {f('forced_per_h')} | "
                          f"{f('outage_s_per_h')} | {f('mean_mbps')} | {f('p5_mbps')} | {row['mean_snr_db']:.1f} | "
                          f"{row['dop_jump_khz']:.1f} |")
            if "gap_closed_pct" in res:
                g, d = res["gap_closed_pct"], res["rl_minus_best_reward"]
                md.append(f"\nRL − best baseline reward per episode: {d[0]:+.2f} [{d[1]:+.2f}, {d[2]:+.2f}] "
                          f"(paired bootstrap); gap closed {g[0]:.0f} % [{g[1]:.0f}, {g[2]:.0f}]; "
                          f"RL seed rewards {res['rl_seed_reward_mean_sd'][0]:.1f} ± {res['rl_seed_reward_mean_sd'][1]:.1f} (sd over seeds)\n")
    (TB / "summary.json").write_text(json.dumps(out, indent=1, default=float))
    (TB / "metrics.md").write_text("# Metrics (mean [95 % bootstrap CI] over 200 test windows)\n" + "\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main()
