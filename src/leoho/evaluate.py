"""Paired evaluation of every policy on the same windows and load seeds.

1. Validation (Dhaka, validation hours): pick each baseline family's parameters and the overall best baseline.
2. Test sets T1 (Dhaka, test hours), T2 (Chattogram, Baltimore; same hours), T3 (Dhaka, next day),
   each with load off ("geom") and on ("load"): all baselines, the offline optimum (and its w_ho sweep on T1) and
   every trained RL seed (best validation checkpoint).
Writes results/eval/episodes.parquet (one row per policy x episode) and results/eval/val_selection.json.
"""
from __future__ import annotations

import argparse
import json
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd

from .config import RESULTS, ROOT, load_config, with_overrides
from .env import site_data
from .policies import baselines as B
from .rollout import metrics, run_oracle, run_policy
from .scenario import build_episode, window_starts
from .sim import RewardModel

SETS = {"T1": ("Dhaka", "test"), "T2_Chattogram": ("Chattogram", "test"), "T2_Baltimore": ("Baltimore", "test"),
        "T3": ("Dhaka", "t3")}
SEED_BASE = {"val": 20_000, "T1": 30_000, "T2_Chattogram": 31_000, "T2_Baltimore": 32_000, "T3": 33_000}
OUT = RESULTS / "eval"


CONDS = ("geom", "load")
SENS = {"load_eirp-3dB": {"load.enabled": True, "link.eirp_density_dbw_per_mhz": None}}   # filled from config - 3 dB


def cond_cfg(base, cond):
    if cond in SENS:
        return with_overrides(base, **{"load.enabled": True,
                                       "link.eirp_density_dbw_per_mhz": base["link"]["eirp_density_dbw_per_mhz"] - 3})
    return with_overrides(base, **{"load.enabled": cond == "load"})


def episodes_spec(cfg, set_name, n):
    site, split = ("Dhaka", "val") if set_name == "val" else SETS[set_name]
    return site, [(int(s), SEED_BASE[set_name] + i) for i, s in enumerate(window_starts(cfg, split, n))]


def _job(args):
    cfg, cond, set_name, site, i, start, seed, sweep_w, dr = args
    ep = build_episode(cfg, site_data(cfg, site), start, seed)
    R = RewardModel(cfg)
    rows = []
    base = {"cond": cond, "set": set_name, "ep": i, "start": start}
    opt_sim, opt_total = run_oracle(cfg, ep, R, dr)
    rows.append(base | {"family": "Optimum", "policy": "Optimum", "w_ho": R.w_ho} | metrics(opt_sim))
    for fam, pols in B.sweep(cfg, cond != "geom").items():
        for p in pols:
            m = metrics(run_policy(cfg, ep, p, R, dr))
            assert opt_total >= m["reward"] - 1e-6, (p.name, opt_total, m["reward"])
            rows.append(base | {"family": fam, "policy": p.name, "w_ho": R.w_ho} | m)
    for w in sweep_w:                                   # optimum frontier for the trade-off curve
        Rw = RewardModel(cfg, w_ho=w)
        s, _ = run_oracle(cfg, ep, Rw, dr)
        m = metrics(s) | {"reward": _reward_under(cfg, ep, s, R)}    # scored with the main w_ho
        rows.append(base | {"family": "OptimumSweep", "policy": f"Optimum(w_ho={w:g})", "w_ho": w} | m)
    return rows


def _reward_under(cfg, ep, sim, R):
    """Reward of a served sequence re-scored with reward model R (so sweep points share one scale)."""
    from .sim import Sim
    s2 = Sim(cfg, ep, R)
    cols = {int(x): i for i, x in enumerate(ep.sat_ids)}
    for sid in sim.log["serving"]:
        s2.step_to(cols[sid] if sid >= 0 else -1)
    return float(sum(s2.log["reward"]))


def validate_baselines(base_cfg, n_val, pool, dr):
    sel = {}
    for cond in ("geom", "load"):
        cfg = cond_cfg(base_cfg, cond)
        site, spec = episodes_spec(cfg, "val", n_val)
        rows = sum(pool.map(_job, [(cfg, cond, "val", site, i, s, sd, [], dr) for i, (s, sd) in enumerate(spec)]), [])
        df = pd.DataFrame(rows)
        m = df.groupby(["family", "policy"])["reward"].mean().reset_index()
        fam_best = m[m.family != "Optimum"].sort_values("reward", ascending=False).groupby("family").head(1)
        sel[cond] = {"per_family": dict(zip(fam_best.family, fam_best.policy)),
                     "best": fam_best.iloc[0].policy, "best_family": fam_best.iloc[0].family,
                     "val_reward": dict(zip(m.policy, m.reward.round(3)))}
    return sel


def rl_rows(cfg, cond, set_name, site, spec, runs, dr):
    from sb3_contrib import MaskablePPO

    from .train import batch_rollout, ppo_act
    rows = []
    for run_dir in runs:
        rc = json.loads(json.dumps(__import__("yaml").safe_load((run_dir / "config.yaml").read_text())))
        rc.pop("run", None)
        rcfg = with_overrides(rc, **{"load.enabled": cond != "geom", "link": cfg["link"]})
        model = MaskablePPO.load(run_dir / "best.zip", device="cpu")
        eps = [build_episode(rcfg, site_data(rcfg, site), s, sd) for s, sd in spec]
        R = RewardModel(rcfg, w_ho=base_w_ho(cfg))
        sims = batch_rollout(rcfg, eps, ppo_act(model), R, dr,
                             k=rcfg["env"]["k_candidates"], orbit_features=rcfg["env"]["orbit_features"])
        for i, s in enumerate(sims):
            rows.append({"cond": cond, "set": set_name, "ep": i, "start": spec[i][0], "family": "RL",
                         "policy": run_dir.name, "w_ho": rc["env"]["reward"]["w_ho"]} | metrics(s))
    return rows


def base_w_ho(cfg):
    return cfg["env"]["reward"]["w_ho"]


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=None, help="windows per test set (default config eval.n_windows)")
    ap.add_argument("--n_val", type=int, default=100)
    ap.add_argument("--runs", default="results/runs", help="directory with trained RL runs")
    ap.add_argument("--tags", default="main,who,abl,bc", help="run tags (subdirectories) to evaluate")
    ap.add_argument("--main_tag", default="main", help="tag evaluated on every test set (others: T1 only)")
    ap.add_argument("--sets", default=",".join(SETS))
    ap.add_argument("--workers", type=int, default=22)
    ap.add_argument("--skip_rules", action="store_true", help="only (re)evaluate RL runs")
    a = ap.parse_args(argv)
    base = load_config()
    n = a.n or base["eval"]["n_windows"]
    OUT.mkdir(parents=True, exist_ok=True)
    from .train import dr_scale_for
    dr = dr_scale_for(base)
    t0 = time.time()
    frames = []
    with Pool(a.workers) as pool:
        if not a.skip_rules:
            sel = validate_baselines(base, a.n_val, pool, dr)
            (OUT / "val_selection.json").write_text(json.dumps(sel, indent=1))
            print("validation selection:", {c: sel[c]["best"] for c in sel}, flush=True)
            sel["load_eirp-3dB"] = sel["load"]           # sensitivity reuses the validation choices of "load"
            (OUT / "val_selection.json").write_text(json.dumps(sel, indent=1))
            for cond in CONDS + tuple(SENS):
                cfg = cond_cfg(base, cond)
                for set_name in (a.sets.split(",") if cond in CONDS else ["T1"]):
                    site, spec = episodes_spec(cfg, set_name, n)
                    sw = base["eval"]["w_ho_sweep"] if set_name == "T1" else []
                    rows = sum(pool.map(_job, [(cfg, cond, set_name, site, i, s, sd, sw, dr)
                                               for i, (s, sd) in enumerate(spec)]), [])
                    frames.append(pd.DataFrame(rows))
                    print(f"{cond} {set_name}: rules+optimum done ({time.time() - t0:.0f}s)", flush=True)
            pd.concat(frames).to_parquet(OUT / "episodes_rules.parquet", index=False)
    runs_root = RESULTS / "runs" if a.runs == "results/runs" else ROOT / a.runs
    rl = []
    for cond in CONDS + tuple(SENS):
        cfg = cond_cfg(base, cond)
        prefix = "geom_" if cond == "geom" else "load_"
        runs = sorted(p for tg in a.tags.split(",") for p in runs_root.glob(f"{tg}/{prefix}*") if (p / "best.zip").exists())
        for set_name in (a.sets.split(",") if cond in CONDS else ["T1"]):
            site, spec = episodes_spec(cfg, set_name, n)
            use = runs if set_name == "T1" else [r for r in runs if r.parent.name == a.main_tag]
            rl += rl_rows(cfg, cond, set_name, site, spec, use, dr)
            print(f"{cond} {set_name}: RL {len(use)} runs done ({time.time() - t0:.0f}s)", flush=True)
    pd.DataFrame(rl).to_parquet(OUT / "episodes_rl.parquet", index=False)
    print("done", round(time.time() - t0), "s")


if __name__ == "__main__":
    main()
