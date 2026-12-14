"""Load Starlink TLEs, keep fresh operational-shell satellites.

Download happens once, outside Python (scripts/download_tle.sh): CelesTrak asks users not to query repeatedly.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from skyfield.api import load, wgs84

from .config import ROOT


def timescale():
    return load.timescale(builtin=True)


def load_tles(path: str | Path, ts=None):
    """Return the satellites in a TLE file, one per NORAD id (latest epoch kept)."""
    ts = ts or timescale()
    p = Path(path)
    sats = load.tle_file(str(p if p.is_absolute() else ROOT / p), ts=ts, reload=False)
    by_id = {}
    for s in sats:
        n = s.model.satnum
        if n not in by_id or s.epoch.tt > by_id[n].epoch.tt:
            by_id[n] = s
    return [by_id[k] for k in sorted(by_id)]


def horizon_start(sats, ts):
    """Simulation start: the median TLE epoch, rounded down to the hour (UTC) - within one day of it."""
    med = float(np.median([s.epoch.tt for s in sats]))
    t = ts.tt_jd(med).utc
    return ts.utc(t.year, t.month, t.day, t.hour)


def filter_sats(sats, t0, max_age_days: float, alt_km: tuple[float, float]):
    """Drop stale TLEs (|epoch - t0| > max_age_days) and keep altitudes inside the operational shells.

    Returns (kept satellites, report dict) so the counts can be reported.
    """
    rep = {"loaded": len(sats)}
    fresh = [s for s in sats if abs(s.epoch.tt - t0.tt) <= max_age_days]
    rep["fresh_epoch"] = len(fresh)
    kept, alts = [], []
    for s in fresh:
        try:
            h = wgs84.height_of(s.at(t0)).km
        except Exception:      # noqa: BLE001  (sgp4 error on decayed objects)
            continue
        if math.isfinite(h) and alt_km[0] <= h <= alt_km[1]:
            kept.append(s)
            alts.append(h)
    rep["in_shells"] = len(kept)
    rep["alt_km_median"] = float(np.median(alts)) if alts else float("nan")
    return kept, rep
