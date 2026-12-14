"""Rule-based handover policies. Interface: reset(); act(obs, mask, info) -> action.

They see exactly the RL observation (serving slot + top-K candidates by elevation); `info` is the same slot data
unnormalized (Sim.slot_info), plus the satellite ids so stateful rules (A3 time-to-trigger) can follow a candidate.
"""
from __future__ import annotations

import numpy as np

from ..link import throughput_mbps


def _best(valid, score):
    s = np.where(valid, score, -np.inf)
    s[0] = -np.inf
    return int(np.argmax(s)) if np.isfinite(s).any() else 0


class Policy:
    name = "policy"

    def reset(self):
        pass

    def act(self, obs, mask, info) -> int:
        raise NotImplementedError


class MaxElevation(Policy):
    def __init__(self, delta_deg=0.0):
        self.delta, self.name = delta_deg, f"MaxElev(D={delta_deg:g})"

    def act(self, obs, mask, info):
        b = _best(mask, info["elev"])
        if not info["serving_up"]:
            return b
        return b if b > 0 and info["elev"][b] > info["elev"][0] + self.delta else 0


class A3(Policy):
    """3GPP event A3: neighbour SNR > serving SNR + offset, held for time-to-trigger seconds."""

    def __init__(self, offset_db=3.0, ttt_s=2):
        self.off, self.ttt, self.name = offset_db, int(ttt_s), f"A3(off={offset_db:g},TTT={ttt_s})"
        self.cnt = {}

    def reset(self):
        self.cnt = {}

    def act(self, obs, mask, info):
        snr, ids = info["obs_snr"], info["ids"]
        if not info["serving_up"]:
            self.cnt = {}
            return _best(mask, snr)
        new = {}
        for k in range(1, len(ids)):
            if mask[k] and snr[k] > snr[0] + self.off:
                new[ids[k]] = self.cnt.get(ids[k], 0) + 1
        self.cnt = new
        ready = [k for k in range(1, len(ids)) if mask[k] and new.get(ids[k], 0) >= self.ttt + 1]
        if ready:
            self.cnt = {}
            return max(ready, key=lambda k: snr[k])
        return 0


class StayUntilLost(Policy):
    name = "StayUntilLost"

    def act(self, obs, mask, info):
        return 0 if info["serving_up"] else _best(mask, info["elev"])


class MaxRemainingTime(Policy):
    """Predictive: keep until forced or SNR < threshold, then take the candidate that stays up the longest."""

    def __init__(self, snr_thr_db=3.0):
        self.thr, self.name = snr_thr_db, f"MaxRemTime(thr={snr_thr_db:g})"

    def act(self, obs, mask, info):
        if info["serving_up"] and info["obs_snr"][0] >= self.thr:
            return 0
        b = _best(mask, info["t_to_set"])
        return b if (b > 0 or not info["serving_up"]) else 0


class MaxEffThroughput(Policy):
    """With load: switch when a candidate's estimated R*(1-load) beats the serving one by a relative margin."""

    def __init__(self, link_cfg, margin=0.2):
        self.link, self.m, self.name = link_cfg, margin, f"MaxEffThr(m={margin:g})"

    def act(self, obs, mask, info):
        est = throughput_mbps(info["obs_snr"], self.link) * (1.0 - info["obs_load"])
        b = _best(mask, est)
        if not info["serving_up"]:
            return b
        return b if b > 0 and est[b] > est[0] * (1.0 + self.m) else 0


def sweep(cfg, with_load: bool):
    """All baseline variants, grouped by family."""
    fam = {
        "MaxElev": [MaxElevation(d) for d in (0, 2, 5, 10)],
        "A3": [A3(o, t) for o in (0, 1, 3, 5) for t in (0, 2, 5)],
        "StayUntilLost": [StayUntilLost()],
        "MaxRemTime": [MaxRemainingTime(s) for s in (0, 3, 6)],
    }
    if with_load:
        fam["MaxEffThr"] = [MaxEffThroughput(cfg["link"], m) for m in (0.0, 0.1, 0.2, 0.3, 0.5, 0.75, 1.0, 1.5)]
    return fam
