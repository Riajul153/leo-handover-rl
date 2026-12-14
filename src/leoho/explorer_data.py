"""Export one test window (all visible satellites per second + every policy's decisions) for the web explorer.

python -m leoho.explorer_data  ->  results/explorer/data.json, then scripts/build_explorer.py inlines it into HTML.
"""
from __future__ import annotations

import json

import numpy as np

from .config import RESULTS, with_overrides, load_config
from .env import site_data
from .geometry import load_geometry, load_report
from .scenario import build_episode, window_starts
from .sim import RewardModel


def main(window: int = 37, cond: str = "load"):
    from sb3_contrib import MaskablePPO

    from .policies import baselines as B
    from .rollout import metrics, run_oracle, run_policy
    from .train import batch_rollout, dr_scale_for, ppo_act
    base = load_config()
    c = with_overrides(base, **{"load.enabled": cond != "geom"})
    sd = site_data(c, "Dhaka")
    start = int(window_starts(c, "test", 200)[window])
    ep = build_episode(c, sd, start, 30_000 + window)
    R, dr = RewardModel(c), dr_scale_for(c)
    sel = json.loads((RESULTS / "eval" / "val_selection.json").read_text())[cond]
    allp = {p.name: p for fam in B.sweep(c, cond != "geom").values() for p in fam}
    sims = {"Optimum (offline, knows the future)": run_oracle(c, ep, R, dr)[0]}
    for fam, label in (("MaxEffThr", "Best rule: max effective throughput"), ("A3", "3GPP A3 rule"),
                       ("MaxElev", "Max elevation"), ("MaxRemTime", "Max remaining time")):
        if fam in sel["per_family"]:
            p = sel["per_family"][fam]
            sims[f"{label} · {p}"] = run_policy(c, ep, allp[p], R, dr)
    rd = RESULTS / "runs" / "main" / f"{cond}_who{c['env']['reward']['w_ho']:g}_seed0"
    if (rd / "best.zip").exists():
        sims["RL · MaskablePPO (seed 0)"] = batch_rollout(c, [ep], ppo_act(MaskablePPO.load(rd / "best.zip", device="cpu")), R, dr)[0]
    g = load_geometry(c, "Dhaka")
    g = g[(g.t >= start) & (g.t < start + ep.T)]
    az = np.full(ep.vis.shape, np.nan)
    col = {int(s): i for i, s in enumerate(ep.sat_ids)}
    az[(g.t - start).to_numpy(), g.sat_id.map(col).to_numpy()] = g.az_deg.to_numpy()
    rnd = lambda a, d=1: [None if not np.isfinite(x) else round(float(x), d) for x in a]  # noqa: E731
    sats = []
    for i, sid in enumerate(ep.sat_ids):
        v = ep.vis[:, i]
        sats.append({"id": int(sid), "el": rnd(np.where(v, ep.elev[:, i], np.nan)), "az": rnd(np.where(v, az[:, i], np.nan)),
                     "snr": rnd(np.where(v, ep.snr[:, i], np.nan)), "load": rnd(np.where(v, ep.load[:, i], np.nan), 2),
                     "mbps": rnd(np.where(v, ep.reff[:, i], np.nan))})
    pols = []
    for name, sm in sims.items():
        m = metrics(sm)
        pols.append({"name": name, "serving": sm.log["serving"], "ho": [int(x) for x in sm.log["ho"]],
                     "mbps": rnd(sm.log["mbps"]), "reward": rnd(np.cumsum(sm.log["reward"]), 2),
                     "summary": {"handovers": m["n_ho"], "mean_mbps": round(m["mean_mbps"], 1),
                                 "reward": round(m["reward"], 1)}})
    rep = load_report(c)
    out = {"site": "Dhaka (23.81° N, 90.41° E)", "cond": cond, "window": window, "start_s": start,
           "t0_utc": rep["t0_utc"], "tle": c["tle_file"].split("/")[-1], "mask_deg": c["elevation_mask_deg"],
           "T": ep.T, "sats": sats, "policies": pols,
           "params": {"w_ho": c["env"]["reward"]["w_ho"], "interruption_ms": c["handover"]["interruption_ms"],
                      "eirp": c["link"]["eirp_density_dbw_per_mhz"], "gt": c["link"]["ue_g_over_t_db_per_k"]}}
    d = RESULTS / "explorer"
    d.mkdir(parents=True, exist_ok=True)
    (d / "data.json").write_text(json.dumps(out, separators=(",", ":")))
    print("explorer data:", len(sats), "satellites,", len(pols), "policies,", (d / "data.json").stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
