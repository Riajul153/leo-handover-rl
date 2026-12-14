"""Time windows, user sites, train/val/test split, and dense per-episode arrays.

An Episode holds, for one 600 s window at one site, (T, N) arrays over the N satellites visible at any step of the
window: geometry from the cache, the link model (true SNR, throughput, Doppler), the per-satellite load, and the
noisy measurements the policy sees. Everything a policy, the environment or the offline optimum needs is here, so
each environment step is only array indexing.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from . import link as L
from .geometry import load_geometry

SPLITS = ("train", "val", "test", "t3")


@dataclass
class Episode:
    site: str
    start_s: int
    sat_ids: np.ndarray            # (N,)
    vis: np.ndarray                # (T, N) bool
    elev: np.ndarray               # deg
    elev_rate: np.ndarray          # deg/s
    range_km: np.ndarray
    range_rate: np.ndarray         # km/s
    t_since_rise: np.ndarray       # s
    t_to_set: np.ndarray           # s
    snr: np.ndarray                # true SNR, dB
    thr: np.ndarray                # Mbit/s before load
    load: np.ndarray               # true load
    reff: np.ndarray               # thr * (1 - load), Mbit/s
    doppler: np.ndarray            # Hz
    doppler_rate: np.ndarray       # Hz/s
    obs_snr: np.ndarray            # noisy SNR the UE measures
    obs_load: np.ndarray           # noisy load
    meta: dict = field(default_factory=dict)

    @property
    def T(self) -> int:
        return self.vis.shape[0]

    @property
    def N(self) -> int:
        return self.vis.shape[1]


class SiteData:
    """Cached geometry of one site, indexed by second for fast window slicing."""

    def __init__(self, cfg: dict, site_name: str):
        df = load_geometry(cfg, site_name)
        self.name = site_name
        self.t = df["t"].to_numpy()
        self.sat = df["sat_id"].to_numpy()
        self.cols = {c: df[c].to_numpy() for c in ("elev_deg", "elev_rate_deg_s", "range_km", "range_rate_km_s",
                                                    "t_since_rise_s", "t_to_set_s")}
        self.horizon = int(cfg["horizon"]["days"] * 86400)
        self.row0 = np.searchsorted(self.t, np.arange(self.horizon + 1))

    def visible_count(self) -> np.ndarray:
        return np.diff(self.row0)


def split_range(cfg: dict, split: str) -> tuple[int, int]:
    a, b = cfg["horizon"]["split_hours"][split]
    return int(a * 3600), int(b * 3600)


def window_starts(cfg: dict, split: str, n: int) -> np.ndarray:
    """n evenly spaced window starts inside a split (paired across policies)."""
    a, b = split_range(cfg, split)
    T = cfg["episode_len_s"]
    return np.linspace(a, b - T, n).round().astype(int)


def build_episode(cfg: dict, sd: SiteData, start: int, seed: int, dop_rate_scale: float | None = None) -> Episode:
    T = int(cfg["episode_len_s"])
    lo, hi = sd.row0[start], sd.row0[start + T]
    t = sd.t[lo:hi] - start
    sat = sd.sat[lo:hi]
    ids, col = np.unique(sat, return_inverse=True)
    N = max(len(ids), 1)

    def dense(name, fill=np.nan):
        a = np.full((T, N), fill, np.float64)
        a[t, col] = sd.cols[name][lo:hi]
        return a

    vis = np.zeros((T, N), bool)
    vis[t, col] = True
    rng = np.random.default_rng([int(seed), int(start), 7])
    lk = cfg["link"]
    rk = dense("range_km")
    rr = dense("range_rate_km_s")
    snr = L.snr_db(rk, lk)
    thr = np.where(vis, L.throughput_mbps(np.nan_to_num(snr, nan=-50.0), lk), 0.0)
    load = L.ou_load(rng, T, N, cfg["load"])
    dop = L.doppler_hz(rr, lk["fc_ghz"])
    drate = np.full((T, N), np.nan)
    drate[1:] = dop[1:] - dop[:-1]
    fwd = np.full((T, N), np.nan)
    fwd[:-1] = dop[1:] - dop[:-1]
    drate = np.where(np.isnan(drate), fwd, drate)
    nz = cfg["noise"]
    obs_snr = snr + nz["snr_db_sigma"] * rng.standard_normal((T, N))
    obs_load = np.clip(load + nz["load_sigma"] * rng.standard_normal((T, N)), 0.0, 1.0) \
        if cfg["load"]["enabled"] else np.zeros((T, N))
    ep = Episode(site=sd.name, start_s=int(start), sat_ids=ids if len(ids) else np.array([-1]), vis=vis,
                 elev=dense("elev_deg", -90.0), elev_rate=dense("elev_rate_deg_s", 0.0), range_km=rk, range_rate=rr,
                 t_since_rise=dense("t_since_rise_s", 0.0), t_to_set=dense("t_to_set_s", 0.0), snr=snr, thr=thr,
                 load=load.astype(np.float64), reff=thr * (1.0 - load), doppler=np.nan_to_num(dop),
                 doppler_rate=np.nan_to_num(drate), obs_snr=obs_snr, obs_load=obs_load,
                 meta={"seed": int(seed), "dop_rate_scale": dop_rate_scale})
    return ep


def doppler_rate_p99(cfg: dict, sd: SiteData, split: str = "train", n: int = 40, seed: int = 0) -> float:
    """99th percentile of |Doppler rate| on training windows (observation scaling)."""
    vals = []
    for s in window_starts(cfg, split, n):
        ep = build_episode(cfg, sd, int(s), seed)
        vals.append(np.abs(ep.doppler_rate[ep.vis]))
    return float(np.percentile(np.concatenate(vals), 99))


def pass_table(sd: SiteData, cfg: dict) -> pd.DataFrame:
    df = load_geometry(cfg, sd.name)
    g = df.groupby("pass_id")
    return pd.DataFrame({"sat_id": g["sat_id"].first(), "dur_s": g["t_since_rise_s"].first() + g["t_to_set_s"].first(),
                         "max_elev": g["elev_deg"].max(), "start": g["t"].min(), "end": g["t"].max()})
