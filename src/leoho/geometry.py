"""Per-second geometry of every visible satellite, cached to Parquet.

For each satellite: find its passes above the mask with Skyfield's find_events (rise / culminate / set), then sample at
1 s only inside the passes, one vectorized call per pass, with frame_latlon_and_rates (elevation, azimuth, slant range
and their rates). Rise and set are searched in a window padded by PAD_S on both sides, so t_since_rise / t_to_set are
the true values from the orbit even for passes cut by the horizon edges.

Output (long format, one row per satellite-second): t, sat_id, pass_id, elev_deg, elev_rate_deg_s, az_deg, range_km,
range_rate_km_s, t_since_rise_s, t_to_set_s.
"""
from __future__ import annotations

import json
import math
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pandas as pd
from skyfield.api import wgs84

from .config import ROOT, load_config
from .tle import filter_sats, horizon_start, load_tles, timescale

PAD_S = 1800.0          # search margin for rise/set outside the horizon (longer than any pass)
_W = {}                 # per-worker state


def site_topos(site: dict):
    return wgs84.latlon(site["lat"], site["lon"], elevation_m=site["alt_m"])


def _init(tle_file, t0_tt, sat_ids, sites, mask, horizon_s):
    ts = timescale()
    sats = {s.model.satnum: s for s in load_tles(tle_file, ts)}
    _W.update(ts=ts, sats=[sats[i] for i in sat_ids], t0=t0_tt, sites=sites, mask=mask, H=horizon_s)


def _passes(sat, topo, ts, t0, H, mask):
    """[(rise_s, set_s)] relative to t0 (float seconds), for passes that overlap [0, H)."""
    a = ts.tt_jd(t0 - PAD_S / 86400.0)
    b = ts.tt_jd(t0 + (H + PAD_S) / 86400.0)
    times, events = sat.find_events(topo, a, b, altitude_degrees=mask)
    out, rise = [], None
    for t, e in zip(times, events):
        s = (t.tt - t0) * 86400.0
        if e == 0:
            rise = s
        elif e == 2 and rise is not None:
            if s > 0 and rise < H:
                out.append((rise, s))
            rise = None
    return out


def _work(chunk):
    ts, t0, H, mask = _W["ts"], _W["t0"], _W["H"], _W["mask"]
    res = {si: [] for si in range(len(_W["sites"]))}
    for k in chunk:
        sat = _W["sats"][k]
        sid = sat.model.satnum
        for si, site in enumerate(_W["sites"]):
            topo = site_topos(site)
            try:
                passes = _passes(sat, topo, ts, t0, H, mask)
            except Exception:      # noqa: BLE001
                continue
            for pi, (r, s) in enumerate(passes):
                lo, hi = max(0, math.ceil(r)), min(H - 1, math.floor(s))
                if hi < lo:
                    continue
                secs = np.arange(lo, hi + 1, dtype=np.float64)
                t = ts.tt_jd(t0 + secs / 86400.0)
                alt, az, dist, alt_rate, _az_rate, range_rate = (sat - topo).at(t).frame_latlon_and_rates(topo)
                el = alt.degrees
                keep = el >= mask - 1e-6          # guard the rise/set rounding
                if not keep.any():
                    continue
                n = int(keep.sum())
                res[si].append(np.column_stack([
                    secs[keep], np.full(n, sid), np.full(n, sid * 1000 + pi),
                    el[keep], alt_rate.degrees.per_second[keep], az.degrees[keep],
                    dist.km[keep], range_rate.km_per_s[keep], secs[keep] - r, s - secs[keep]]))
    return {si: (np.concatenate(v) if v else np.zeros((0, 10))) for si, v in res.items()}


COLS = ["t", "sat_id", "pass_id", "elev_deg", "elev_rate_deg_s", "az_deg", "range_km", "range_rate_km_s",
        "t_since_rise_s", "t_to_set_s"]


def to_frame(a: np.ndarray) -> pd.DataFrame:
    df = pd.DataFrame(a, columns=COLS)
    for c in ("t", "sat_id"):
        df[c] = df[c].astype(np.int32)
    df["pass_id"] = df["pass_id"].astype(np.int64)
    for c in COLS[3:]:
        df[c] = df[c].astype(np.float32)
    return df.sort_values(["t", "sat_id"], kind="stable").reset_index(drop=True)


def cache_dir(cfg) -> Path:
    tag = Path(cfg["tle_file"]).stem
    d = ROOT / "data" / "cache" / tag
    d.mkdir(parents=True, exist_ok=True)
    return d


def build_cache(cfg=None, workers: int = 22, sat_limit: int | None = None, sites=None) -> dict:
    """Compute and cache geometry for every configured site over the whole horizon. Returns the report dict."""
    cfg = cfg or load_config()
    ts = timescale()
    sats = load_tles(cfg["tle_file"], ts)
    t0 = horizon_start(sats, ts)
    kept, rep = filter_sats(sats, t0, cfg["tle_max_epoch_age_days"], tuple(cfg["shell_alt_km"]))
    if sat_limit:
        kept = kept[:sat_limit]
    sites = sites or cfg["sites"]["train"] + cfg["sites"]["test"]
    H = int(cfg["horizon"]["days"] * 86400)
    ids = [s.model.satnum for s in kept]
    chunks = [list(range(i, len(ids), workers * 4)) for i in range(workers * 4)]
    tic = time.time()
    with Pool(workers, initializer=_init,
              initargs=(cfg["tle_file"], t0.tt, ids, sites, cfg["elevation_mask_deg"], H)) as pool:
        parts = pool.map(_work, chunks)
    d = cache_dir(cfg)
    rep |= {"t0_utc": t0.utc_iso(), "horizon_s": H, "mask_deg": cfg["elevation_mask_deg"],
            "n_sats_used": len(ids), "seconds": round(time.time() - tic, 1), "sites": {}}
    for si, site in enumerate(sites):
        df = to_frame(np.concatenate([p[si] for p in parts]))
        df.to_parquet(d / f"geom_{site['name']}.parquet", index=False)
        vis = np.bincount(df["t"].to_numpy(), minlength=H)
        rep["sites"][site["name"]] = {"rows": len(df), "passes": int(df["pass_id"].nunique()),
                                      "visible_min": int(vis.min()), "visible_mean": float(vis.mean()),
                                      "visible_max": int(vis.max()), "seconds_with_none": int((vis == 0).sum())}
    (d / "geometry_report.json").write_text(json.dumps(rep, indent=1))
    return rep


def load_geometry(cfg, site_name: str) -> pd.DataFrame:
    return pd.read_parquet(cache_dir(cfg) / f"geom_{site_name}.parquet")


def load_report(cfg) -> dict:
    return json.loads((cache_dir(cfg) / "geometry_report.json").read_text())
