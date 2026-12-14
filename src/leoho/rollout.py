"""Run any policy (rule, RL or the offline optimum) through the same Sim and compute per-episode metrics."""
from __future__ import annotations

import numpy as np

from .policies import oracle
from .scenario import Episode
from .sim import RewardModel, Sim


def metrics(sim: Sim) -> dict:
    lg = sim.log
    T = len(lg["reward"])
    hours = T / 3600.0
    mb = np.asarray(lg["mbps"])
    jumps = np.asarray(lg["dop_jump_hz"], float)
    jumps = jumps[np.isfinite(jumps)]
    snr = np.asarray(lg["snr"], float)
    return {"reward": float(np.sum(lg["reward"])), "ho_per_h": sum(lg["ho"]) / hours,
            "forced_per_h": sum(lg["forced"]) / hours, "outage_s_per_h": sum(lg["outage"]) / hours,
            "mean_mbps": float(mb.mean()), "p5_mbps": float(np.percentile(mb, 5)),
            "mean_snr_db": float(np.nanmean(snr)) if np.isfinite(snr).any() else float("nan"),
            "dop_jump_khz": float(jumps.mean() / 1e3) if len(jumps) else float("nan"), "n_ho": int(sum(lg["ho"]))}


def run_policy(cfg, ep: Episode, policy, R: RewardModel | None = None, dr_scale: float = 1000.0, **simkw):
    sim = Sim(cfg, ep, R, dop_rate_scale=dr_scale, **simkw)
    policy.reset()
    done = False
    while not done:
        obs = sim.observe()
        a = policy.act(obs, sim.mask.copy(), sim.slot_info())
        _, done = sim.step(int(a))
    return sim


def run_oracle(cfg, ep: Episode, R: RewardModel | None = None, dr_scale: float = 1000.0):
    """Solve the DP, then replay its decisions through the Sim (reward consistency check)."""
    R = R or RewardModel(cfg)
    sim = Sim(cfg, ep, R, dop_rate_scale=dr_scale)
    total, path = oracle.solve(ep, R, sim.serving)
    for c in path:
        sim.step_to(int(c))
    return sim, total
