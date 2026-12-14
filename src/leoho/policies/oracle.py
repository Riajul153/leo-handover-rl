"""The offline optimum, an exact dynamic program (Viterbi pass) over the satellites visible at each step.

Uses the true SNR and load and the SAME per-step reward as the environment (sim.RewardModel.tables):
    V_t(s) = max( V_{t-1}(s) + stay_t(s),  max_{s' != s} V_{t-1}(s') + ho_t(s) )
O(T * N) per episode with the top-2 trick (the arrival reward does not depend on where it came from).
State N = "unserved" (only reachable when nothing is visible). It is an upper bound, not a realistic policy.
"""
from __future__ import annotations

import numpy as np

from ..scenario import Episode
from ..sim import RewardModel

NEG = -1e18


def solve(ep: Episode, R: RewardModel, s0: int):
    """Return (total reward, serving column per step, -1 = unserved). s0 = serving column before t=0 (-1 if none)."""
    stay, ho, _ = R.tables(ep)
    T, N = ep.vis.shape
    NONE = N
    V = np.full(N + 1, NEG)
    V[NONE if s0 < 0 else s0] = 0.0
    back = np.zeros((T, N + 1), np.int32)
    idx = np.arange(N + 1)
    for t in range(T):
        vis = ep.vis[t]
        o = np.argsort(V)[::-1]
        b1, b2 = o[0], o[1] if N + 1 > 1 else o[0]
        other_best = np.where(idx == b1, V[b2], V[b1])
        other_arg = np.where(idx == b1, b2, b1)
        Vn = np.full(N + 1, NEG)
        st = np.full(N + 1, NEG)
        st[:N] = V[:N] + stay[t]
        sw = np.full(N + 1, NEG)
        sw[:N] = other_best[:N] + ho[t]
        use_stay = st >= sw
        Vn[:N] = np.where(vis, np.maximum(st[:N], sw[:N]), NEG)
        back[t, :N] = np.where(use_stay[:N], idx[:N], other_arg[:N])
        if not vis.any():
            Vn[NONE] = V[b1] - R.w_out
            back[t, NONE] = b1
        Vn[Vn < NEG / 2] = NEG
        V = Vn
    s = int(np.argmax(V))
    total = float(V[s])
    path = np.empty(T, int)
    for t in range(T - 1, -1, -1):
        path[t] = s
        s = back[t, s]
    return total, np.where(path == NONE, -1, path)
