"""Gymnasium environment around Sim. Discrete(K+1): 0 = stay, k = switch to candidate slot k.

action_masks() forbids "stay" when the serving satellite has set and forbids empty slots (MaskablePPO).
Each reset samples a training site, a 600 s window inside the split's hours and a load/noise seed.
"""
from __future__ import annotations

import gymnasium as gym
import numpy as np

from .scenario import SiteData, build_episode, split_range
from .sim import N_FEAT, N_GLOBAL, RewardModel, Sim

_SITES: dict = {}


def site_data(cfg, name) -> SiteData:
    key = (cfg["tle_file"], name)
    if key not in _SITES:
        _SITES[key] = SiteData(cfg, name)
    return _SITES[key]


class HandoverEnv(gym.Env):
    metadata = {"render_modes": []}

    def __init__(self, cfg: dict, split: str = "train", sites=None, dr_scale: float = 1000.0, w_ho=None,
                 starts=None, seeds=None):
        self.cfg = cfg
        self.sites = sites or [s["name"] for s in cfg["sites"]["train"]]
        self.split = split
        self.K = cfg["env"]["k_candidates"]
        self.R = RewardModel(cfg, w_ho=w_ho)
        self.dr = dr_scale
        self.fixed = list(zip(starts, seeds)) if starts is not None else None   # deterministic eval windows
        self._i = 0
        d = (self.K + 1) * N_FEAT + N_GLOBAL
        self.observation_space = gym.spaces.Box(-np.inf, np.inf, (d,), np.float32)
        self.action_space = gym.spaces.Discrete(self.K + 1)
        self.sim = None

    def reset(self, *, seed=None, options=None):
        super().reset(seed=seed)
        site = self.sites[int(self.np_random.integers(len(self.sites)))]
        sd = site_data(self.cfg, site)
        if self.fixed:
            start, ep_seed = self.fixed[self._i % len(self.fixed)]
            self._i += 1
        else:
            a, b = split_range(self.cfg, self.split)
            start = int(self.np_random.integers(a, b - self.cfg["episode_len_s"] + 1))
            ep_seed = int(self.np_random.integers(2**31 - 1))
        self.ep = build_episode(self.cfg, sd, start, ep_seed)
        self.sim = Sim(self.cfg, self.ep, self.R, dop_rate_scale=self.dr)
        return self.sim.observe(), {}

    def action_masks(self):
        return self.sim.mask.copy()

    def step(self, action):
        r, done = self.sim.step(int(action))
        obs = self.sim.observe() if not done else np.zeros(self.observation_space.shape, np.float32)
        if done:
            obs = self._last_obs_safe()
        return obs, r, False, done, {}

    def _last_obs_safe(self):
        # window end is a truncation (time limit), not a terminal state: return a valid-looking observation
        sim = self.sim
        sim.t -= 1
        o = sim.observe()
        sim.t += 1
        return o
