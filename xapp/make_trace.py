"""Replay one simulator window as (1) a KPM-like indication stream and (2) an ephemeris file (orbit features)."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from leoho.config import load_config, with_overrides  # noqa: E402
from leoho.env import site_data  # noqa: E402
from leoho.scenario import build_episode, window_starts  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--site", default="Dhaka")
    ap.add_argument("--set", default="test")
    ap.add_argument("--window", type=int, default=37)
    ap.add_argument("--seed", type=int, default=30_037)
    ap.add_argument("--load", default="on")
    ap.add_argument("--config", default=None)
    ap.add_argument("--out", default="xapp/trace")
    a = ap.parse_args()
    cfg = with_overrides(load_config(a.config), **{"load.enabled": a.load == "on"})
    start = int(window_starts(cfg, a.set, 200)[a.window])
    ep = build_episode(cfg, site_data(cfg, a.site), start, a.seed)
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    v0 = np.flatnonzero(ep.vis[0])
    first = int(ep.sat_ids[v0[np.argmax(ep.elev[0, v0])]])
    eph, kpm = [], []
    for t in range(ep.T):
        cols = np.flatnonzero(ep.vis[t])
        eph.append({"t": t, "sats": {int(ep.sat_ids[c]): [float(ep.elev[t, c]), float(ep.elev_rate[t, c]),
                                                          float(ep.t_to_set[t, c]), float(ep.t_since_rise[t, c]),
                                                          float(ep.doppler[t, c]), float(ep.doppler_rate[t, c])]
                                     for c in cols}})
        kpm.append({"t": t, "ue": 1, "serving_cell_at_start": first if t == 0 else None,
                    "meas": [{"cell": int(ep.sat_ids[c]), "L1M.SS-SINR": round(float(ep.obs_snr[t, c]), 6),
                              "RRU.PrbUsedDl": round(float(ep.obs_load[t, c]) * 100.0, 6)} for c in cols]})
    (out / "ephemeris.json").write_text(json.dumps({"site": a.site, "start_s": start, "fields": [
        "elev_deg", "elev_rate_deg_s", "t_to_set_s", "t_since_rise_s", "doppler_hz", "doppler_rate_hz_s"],
        "steps": eph}))
    with open(out / "kpm.jsonl", "w") as f:
        f.writelines(json.dumps(k) + "\n" for k in kpm)
    (out / "meta.json").write_text(json.dumps(vars(a) | {"start_s": start}))
    print(f"trace: {a.site} window {a.window} (start {start} s), {ep.T} indications, {ep.N} satellites -> {out}")


if __name__ == "__main__":
    main()
