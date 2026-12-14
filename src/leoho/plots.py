"""All figures. python -m leoho.plots"""
from __future__ import annotations

import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from . import link as L  # noqa: E402
from .config import RESULTS, ROOT, load_config, with_overrides  # noqa: E402
from .env import site_data  # noqa: E402
from .geometry import load_geometry, load_report  # noqa: E402
from .scenario import build_episode, pass_table, window_starts  # noqa: E402

FIG = RESULTS / "figures"
EV = RESULTS / "eval"
COL = {"Optimum": "#111111", "RL": "#d62728", "MaxElev": "#1f77b4", "A3": "#2ca02c", "StayUntilLost": "#9467bd",
       "MaxRemTime": "#ff7f0e", "MaxEffThr": "#8c564b", "OptimumSweep": "#111111"}

plt.rcParams.update({"figure.dpi": 130, "savefig.bbox": "tight", "axes.grid": True, "grid.alpha": 0.3,
                     "axes.spines.top": False, "axes.spines.right": False, "font.size": 9})


def fig_geometry(cfg):
    rep = load_report(cfg)
    fig, ax = plt.subplots(1, 3, figsize=(13, 3.4))
    for name in rep["sites"]:
        sd = site_data(cfg, name)
        v = sd.visible_count()[:86400]
        vm = v.reshape(-1, 60)
        x = np.arange(len(vm)) / 60
        ln = ax[0].plot(x, vm.mean(1), lw=1, label=f"{name} (mean {v.mean():.1f}, min {v.min()})")
        ax[0].fill_between(x, vm.min(1), vm.max(1), color=ln[0].get_color(), alpha=0.15, lw=0)
    ax[0].set(xlabel="hours from start (UTC " + rep["t0_utc"][:16] + ")", ylabel="satellites above 25°",
              title="Visible Starlink satellites (per-minute mean, band = min-max)")
    ax[0].legend(fontsize=7)
    pt = pass_table(site_data(cfg, "Dhaka"), cfg)
    ax[1].hist(pt["dur_s"] / 60, bins=40, color="#1f77b4")
    ax[1].set(xlabel="pass duration above 25° (min)", ylabel="passes", title=f"Dhaka passes (median {pt.dur_s.median()/60:.1f} min)")
    df = load_geometry(cfg, "Dhaka")
    best = pt.sort_values("max_elev").iloc[-1]
    g = df[df.pass_id == best.name] if best.name in set(df.pass_id) else df[df.pass_id == pt.index[-1]]
    tt = g["t"] - g["t"].iloc[0]
    ax[2].plot(tt, g["elev_deg"], label="elevation (°)", color="k")
    ax2 = ax[2].twinx()
    ax2.plot(tt, L.doppler_hz(g["range_rate_km_s"], cfg["link"]["fc_ghz"]) / 1e3, color="#d62728", label="Doppler (kHz)")
    ax2.plot(tt, L.delay_ms(g["range_km"]) * 10, color="#1f77b4", ls="--", label="delay ×10 (ms)")
    ax[2].set(xlabel="time in pass (s)", ylabel="elevation (°)",
              title=f"One near-overhead pass (sat {int(best.sat_id)})")
    ax2.set_ylabel("Doppler (kHz) / delay×10 (ms)")
    h1, l1 = ax[2].get_legend_handles_labels()
    h2, l2 = ax2.get_legend_handles_labels()
    ax[2].legend(h1 + h2, l1 + l2, fontsize=7, loc="lower center")
    fig.savefig(FIG / "fig1_geometry.png")
    plt.close(fig)


def fig_timeline(cfg, cond="load"):
    from sb3_contrib import MaskablePPO

    from .policies import baselines as B
    from .rollout import run_oracle, run_policy
    from .sim import RewardModel
    from .train import batch_rollout, dr_scale_for, ppo_act
    c = with_overrides(cfg, **{"load.enabled": cond != "geom"})
    sd = site_data(c, "Dhaka")
    s = int(window_starts(c, "test", 200)[37])
    ep = build_episode(c, sd, s, 30_037)
    R, dr = RewardModel(c), dr_scale_for(c)
    sel = json.loads((EV / "val_selection.json").read_text())[cond]
    allp = {p.name: p for fam in B.sweep(c, cond != "geom").values() for p in fam}
    sims = {"Optimum": run_oracle(c, ep, R, dr)[0]}
    for fam in ("MaxElev", "A3", "MaxRemTime", "MaxEffThr"):
        if fam in sel["per_family"]:
            sims[sel["per_family"][fam]] = run_policy(c, ep, allp[sel["per_family"][fam]], R, dr)
    rd = RESULTS / "runs" / "main" / f"{cond}_who{c['env']['reward']['w_ho']:g}_seed0"
    if (rd / "best.zip").exists():
        sims["RL (seed 0)"] = batch_rollout(c, [ep], ppo_act(MaskablePPO.load(rd / "best.zip", device="cpu")), R, dr)[0]
    ids = sorted({x for sm in sims.values() for x in sm.log["serving"] if x >= 0})
    cmap = plt.get_cmap("tab20")
    colr = {sid: cmap(i % 20) for i, sid in enumerate(ids)}
    names = list(sims)
    fig, ax = plt.subplots(3, 1, figsize=(12, 7.5), sharex=True, gridspec_kw={"height_ratios": [2.2, 1, 1]})
    for j, name in enumerate(names):
        sm = sims[name]
        srv = np.asarray(sm.log["serving"])
        y = len(names) - 1 - j
        cut = np.flatnonzero(np.diff(srv)) + 1
        for a, b in zip(np.r_[0, cut], np.r_[cut, len(srv)]):
            ax[0].barh(y, b - a, left=a, height=0.7, color=colr.get(srv[a], "w"), edgecolor="white", lw=0.4)
        hot = np.flatnonzero(sm.log["ho"])
        ax[0].plot(hot, np.full(len(hot), y + 0.42), "v", ms=3.5, color="k")
        lab = f"{name}: {len(hot)} HO, {np.mean(sm.log['mbps']):.1f} Mbit/s"
        ln = ax[1].plot(pd.Series(sm.log["mbps"]).rolling(10, min_periods=1).mean(), lw=1, label=lab)
        ax[2].plot(sm.log["snr"], lw=0.8, color=ln[0].get_color())
    ax[0].set_yticks(range(len(names)), names[::-1], fontsize=8)
    ax[0].grid(False)
    ax[0].set_title(f"One 10-minute test window, Dhaka ({'geometry only' if cond == 'geom' else 'with load'}): "
                    "colour = serving satellite, ▼ = handover")
    ax[1].set(ylabel="delivered Mbit/s\n(10 s mean)")
    ax[1].legend(fontsize=7, ncol=2, loc="lower left")
    ax[2].set(xlabel="time (s)", ylabel="serving SNR (dB)")
    fig.savefig(FIG / f"fig2_timeline_{cond}.png")
    plt.close(fig)


def _fam(p):
    return p.split("(")[0] if not p.startswith(("load_", "geom_")) else "RL"


def fig_tradeoff(cfg):
    rules = pd.read_parquet(EV / "episodes_rules.parquet")
    rl = pd.read_parquet(EV / "episodes_rl.parquet") if (EV / "episodes_rl.parquet").exists() else pd.DataFrame()
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.4))
    for k, cond in enumerate(("geom", "load")):
        r = rules[(rules.cond == cond) & (rules.set == "T1")]
        m = r.groupby(["family", "policy"])[["ho_per_h", "mean_mbps"]].mean().reset_index()
        for fam, g in m.groupby("family"):
            if fam == "Optimum":
                continue
            g = g.sort_values("ho_per_h")
            style = dict(marker="o", ms=3, lw=1.2, color=COL.get(fam, "grey"))
            if fam == "OptimumSweep":
                ax[k].plot(g.ho_per_h, g.mean_mbps, label="Optimum (w_ho sweep)", **(style | {"lw": 2.2}))
            else:
                ax[k].plot(g.ho_per_h, g.mean_mbps, label=fam, **style)
        if not rl.empty:
            d = rl[(rl.cond == cond) & (rl.set == "T1")]
            pts = d.groupby(["w_ho", "policy"])[["ho_per_h", "mean_mbps"]].mean().reset_index()
            pts = pts[~pts.policy.str.contains("_K|noorbit|noise|_bc")]
            agg = pts.groupby("w_ho")[["ho_per_h", "mean_mbps"]].agg(["mean", "std"])
            for w, row in agg.iterrows():
                ax[k].errorbar(row[("ho_per_h", "mean")], row[("mean_mbps", "mean")], xerr=row[("ho_per_h", "std")],
                               yerr=row[("mean_mbps", "std")], fmt="*", ms=11, color=COL["RL"],
                               label="RL (MaskablePPO)" if w == agg.index[0] else None)
                ax[k].annotate(f"w_ho={w:g}", (row[("ho_per_h", "mean")], row[("mean_mbps", "mean")]),
                               textcoords="offset points", xytext=(6, -10), fontsize=7, color=COL["RL"])
        ax[k].set(xscale="symlog", xlabel="handovers per hour", ylabel="mean delivered throughput (Mbit/s)",
                  title=f"T1 Dhaka test hours — {'geometry only' if cond == 'geom' else 'with satellite load'}")
        ax[k].legend(fontsize=7)
    fig.savefig(FIG / "fig3_tradeoff.png")
    plt.close(fig)


def fig_bars(cfg):
    summ = json.loads((RESULTS / "tables" / "summary.json").read_text())
    for cond in ("geom", "load"):
        keys = [k for k in summ if k.split("/")[0] == cond]
        fig, ax = plt.subplots(2, len(keys), figsize=(3.6 * len(keys), 6), squeeze=False)
        for j, key in enumerate(keys):
            tab = summ[key]["table"]
            names = [t["policy"] for t in tab]
            for i, (m, lab) in enumerate((("mean_mbps", "mean Mbit/s"), ("ho_per_h", "handovers / h"))):
                mu = np.array([t[m] for t in tab])
                err = np.array([[t[m] - t[m + "_lo"] for t in tab], [t[m + "_hi"] - t[m] for t in tab]])
                cols = [COL["RL"] if n.startswith("RL") else COL["Optimum"] if n == "Optimum" else
                        COL.get(_fam(n), "grey") for n in names]
                ax[i, j].bar(range(len(names)), mu, yerr=err, color=cols, capsize=2)
                ax[i, j].set_xticks(range(len(names)), names, rotation=60, ha="right", fontsize=6)
                ax[i, j].set_ylabel(lab)
                if i == 0:
                    ax[i, j].set_title(key.split("/")[1])
        fig.suptitle(f"Per-policy metrics with 95 % bootstrap CIs ({'geometry only' if cond == 'geom' else 'with load'})")
        fig.savefig(FIG / f"fig4_bars_{cond}.png")
        plt.close(fig)


def fig_generalization(cfg):
    summ = json.loads((RESULTS / "tables" / "summary.json").read_text())
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.8))
    for k, cond in enumerate(("geom", "load")):
        sets = [s for s in ("T1", "T2_Chattogram", "T2_Baltimore", "T3") if f"{cond}/{s}" in summ]
        names = [t["policy"] for t in summ[f"{cond}/{sets[0]}"]["table"]]
        w = 0.8 / len(names)
        for i, n in enumerate(names):
            v = []
            for s in sets:
                tab = {t["policy"]: t for t in summ[f"{cond}/{s}"]["table"]}
                opt = tab["Optimum"]["reward"]
                v.append(tab[n]["reward"] / opt * 100 if n in tab else np.nan)
            ax[k].bar(np.arange(len(sets)) + i * w, v, w, label=n,
                      color=COL["RL"] if n.startswith("RL") else COL["Optimum"] if n == "Optimum" else COL.get(_fam(n), "grey"))
        ax[k].set_xticks(np.arange(len(sets)) + 0.4 - w / 2, sets)
        ax[k].set(ylabel="episode reward, % of offline optimum", ylim=(50, 101),
                  title=f"Generalization ({'geometry only' if cond == 'geom' else 'with load'})")
        ax[k].legend(fontsize=6, ncol=2, loc="lower left")
    fig.savefig(FIG / "fig5_generalization.png")
    plt.close(fig)


def fig_training(cfg):
    runs = sorted((RESULTS / "runs" / "main").glob("*"))
    fig, ax = plt.subplots(1, 2, figsize=(11, 3.6))
    for k, cond in enumerate(("geom", "load")):
        for rd in runs:
            if not rd.name.startswith(cond) or not (rd / "val_curve.csv").exists():
                continue
            v = pd.read_csv(rd / "val_curve.csv")
            ax[k].plot(v.steps / 1e6, v.val_reward, lw=1, label=rd.name.split("_")[-1])
        ax[k].set(xlabel="training steps (M)", ylabel="validation reward / episode",
                  title=f"MaskablePPO validation curves ({'geometry only' if cond == 'geom' else 'with load'})")
        ax[k].legend(fontsize=7)
    fig.savefig(FIG / "fig6_training.png")
    plt.close(fig)


def main():
    cfg = load_config()
    FIG.mkdir(parents=True, exist_ok=True)
    fig_geometry(cfg)
    if (EV / "episodes_rules.parquet").exists():
        fig_tradeoff(cfg)
        for c in ("geom", "load"):
            fig_timeline(cfg, c)
    if (RESULTS / "tables" / "summary.json").exists():
        fig_bars(cfg)
        fig_generalization(cfg)
    fig_training(cfg)
    print("figures in", FIG)


if __name__ == "__main__":
    main()
