"""The shared reward and the step logic used by the environment, the baselines and the metrics.

Per step t, with serving satellite s and a handover indicator h (s != previous serving):
    r_t = R_eff,t(s) * (1 - f_int * h) / R_max - w_ho * h - w_out * outage_t(s)
where f_int = interruption_ms / 1000 (50 ms of a 1 s step = 5 %) and outage = serving below the mask or
true SNR < snr_outage_db . If nothing is visible the user is unserved: r_t = -w_out. The offline optimum
(policies/oracle.py) maximizes the sum of exactly these r_t.
"""
from __future__ import annotations

import numpy as np

from . import link as L
from .scenario import Episode

N_FEAT = 9           # per slot: elev, elev rate, obs SNR, t_to_set, t_since_rise, Doppler, Doppler rate, obs load, valid
N_GLOBAL = 2


class RewardModel:
    def __init__(self, cfg: dict, w_ho: float | None = None, w_out: float | None = None):
        rw = cfg["env"]["reward"]
        self.w_ho = rw["w_ho"] if w_ho is None else w_ho
        self.w_out = rw["w_out"] if w_out is None else w_out
        self.f_int = L.interruption_fraction(cfg["handover"], cfg["dt_s"])
        self.r_max = L.r_max_mbps(cfg["link"])
        self.snr_out = cfg["link"]["snr_outage_db"]

    def tables(self, ep: Episode):
        """(T, N) per-step rewards for staying on s and for arriving at s by a handover, plus outage flags."""
        out = (~ep.vis) | (np.nan_to_num(ep.snr, nan=-99.0) < self.snr_out)
        stay = ep.reff / self.r_max - self.w_out * out
        ho = ep.reff * (1.0 - self.f_int) / self.r_max - self.w_ho - self.w_out * out
        return stay, ho, out

    def delivered_mbps(self, ep: Episode, t: int, s: int, h: bool) -> float:
        if s < 0:
            return 0.0
        return float(ep.reff[t, s] * (1.0 - self.f_int * h))


class Sim:
    """One episode: serving column, step(), observation slots. Action 0 = stay, k = switch to slot k."""

    def __init__(self, cfg: dict, ep: Episode, reward: RewardModel | None = None, dop_rate_scale: float = 1000.0,
                 k: int | None = None, orbit_features: bool | None = None):
        self.cfg, self.ep = cfg, ep
        self.R = reward or RewardModel(cfg)
        self.stay_r, self.ho_r, self.out = self.R.tables(ep)
        self.K = k or cfg["env"]["k_candidates"]
        self.orbit = cfg["env"]["orbit_features"] if orbit_features is None else orbit_features
        self.dr_scale = dop_rate_scale
        self.t = 0
        vis0 = np.flatnonzero(ep.vis[0])
        self.serving = int(vis0[np.argmax(ep.elev[0, vis0])]) if len(vis0) else -1   # same start for every policy
        self.last_ho_t = -10_000
        self.ho_times: list[int] = []
        self.log = {k: [] for k in ("serving", "ho", "forced", "outage", "mbps", "snr", "reward", "dop_jump_hz")}
        self._slots()

    # ------------------------------------------------------------------ observation
    def _slots(self):
        ep, t = self.ep, self.t
        vis = np.flatnonzero(ep.vis[t])
        others = vis[vis != self.serving]
        others = others[np.argsort(-ep.elev[t, others], kind="stable")][: self.K]
        cols = np.full(self.K + 1, -1, int)
        if self.serving >= 0:
            cols[0] = self.serving
        cols[1: 1 + len(others)] = others
        self.slot_cols = cols
        mask = np.zeros(self.K + 1, bool)
        mask[0] = self.serving >= 0 and ep.vis[t, self.serving]          # stay only if the serving sat is still up
        mask[1:] = cols[1:] >= 0
        if not mask.any():                                               # nothing visible: "stay" (unserved)
            mask[0] = True
        self.mask = mask

    def observe(self) -> np.ndarray:
        ep, t = self.ep, self.t
        f = np.zeros((self.K + 1, N_FEAT), np.float32)
        for i, c in enumerate(self.slot_cols):
            if c < 0 or not ep.vis[t, c]:
                continue
            f[i] = (ep.elev[t, c] / 90.0, ep.elev_rate[t, c] / 1.0, ep.obs_snr[t, c] / 20.0,
                    ep.t_to_set[t, c] / 300.0 if self.orbit else 0.0,
                    ep.t_since_rise[t, c] / 300.0 if self.orbit else 0.0,
                    ep.doppler[t, c] / 50e3, ep.doppler_rate[t, c] / self.dr_scale, ep.obs_load[t, c], 1.0)
        recent = sum(1 for x in self.ho_times if t - x < 60)
        g = np.array([min(t - self.last_ho_t, 600) / 60.0, recent / 10.0], np.float32)
        return np.concatenate([f.ravel(), g])

    def slot_info(self) -> dict:
        """Raw (unnormalized) slot values for rule-based policies; same information as the observation vector."""
        ep, t, c = self.ep, self.t, self.slot_cols
        ok = c >= 0
        cc = np.where(ok, c, 0)
        return {"cols": c, "ids": np.where(ok, ep.sat_ids[cc], -1), "valid": self.mask.copy(),
                "elev": np.where(ok, ep.elev[t, cc], -90.0), "obs_snr": np.where(ok, ep.obs_snr[t, cc], -99.0),
                "obs_load": np.where(ok, ep.obs_load[t, cc], 1.0), "t_to_set": np.where(ok, ep.t_to_set[t, cc], 0.0),
                "serving_up": bool(self.mask[0] and self.serving >= 0), "t": t}

    # ------------------------------------------------------------------ dynamics
    def step_to(self, new: int):
        """Serve column `new` at step t (any visible satellite, or -1 if none visible). Returns reward."""
        ep, t = self.ep, self.t
        if new >= 0 and not ep.vis[t, new]:
            raise ValueError("cannot serve an invisible satellite")
        if new < 0 and ep.vis[t].any():
            raise ValueError("must serve a satellite when one is visible")
        old = self.serving
        h = new >= 0 and new != old
        forced = h and (old < 0 or not ep.vis[t, old])
        if new < 0:
            r, outage = -self.R.w_out, True
        else:
            r = float(self.ho_r[t, new] if h else self.stay_r[t, new])
            outage = bool(self.out[t, new])
        jump = abs(ep.doppler[t, new] - ep.doppler[t, old]) if (h and old >= 0 and ep.vis[t, old]) else (
            abs(ep.doppler[t, new] - ep.doppler[t - 1, old]) if (h and old >= 0 and t > 0) else np.nan)
        lg = self.log
        lg["serving"].append(int(ep.sat_ids[new]) if new >= 0 else -1)
        lg["ho"].append(bool(h))
        lg["forced"].append(bool(forced))
        lg["outage"].append(outage)
        lg["mbps"].append(self.R.delivered_mbps(ep, t, new, h))
        lg["snr"].append(float(ep.snr[t, new]) if new >= 0 else np.nan)
        lg["reward"].append(r)
        lg["dop_jump_hz"].append(float(jump) if h else np.nan)
        if h:
            self.last_ho_t = t
            self.ho_times.append(t)
        self.serving = new
        self.t += 1
        done = self.t >= ep.T
        if not done:
            if self.serving >= 0 and not ep.vis[self.t, self.serving]:
                pass                                 # serving set: the mask forces a switch at the next step
            self._slots()
        return r, done

    def step(self, action: int):
        if not self.mask[action]:
            raise ValueError(f"masked action {action}")
        if action == 0:
            new = self.serving if (self.serving >= 0 and self.ep.vis[self.t, self.serving]) else -1
        else:
            new = int(self.slot_cols[action])
        return self.step_to(new)
