"""Optional variant "BC+PPO": behaviour-cloning warm start on the offline optimum's actions.

Data: training windows only. At each step the optimum's choice is mapped to the observation slots
(0 = stay, k = candidate slot k); steps where its satellite is not among the K+1 slots are skipped (the policy
cannot express them). The cloned policy then seeds MaskablePPO (train.py --bc).
Training on the optimum's true-future decisions from noisy current measurements is imitation of a privileged
expert; PPO refines it with the shared reward.
"""
from __future__ import annotations

from multiprocessing import Pool

import numpy as np
import torch

from .env import site_data
from .policies import oracle
from .scenario import build_episode, split_range
from .sim import RewardModel, Sim


def _collect(args):
    cfg, site, start, seed, dr = args
    ep = build_episode(cfg, site_data(cfg, site), start, seed)
    R = RewardModel(cfg)
    sim = Sim(cfg, ep, R, dop_rate_scale=dr)
    _, path = oracle.solve(ep, R, sim.serving)
    X, M, A = [], [], []
    for c in path:
        obs, mask = sim.observe(), sim.mask.copy()
        hit = np.flatnonzero(sim.slot_cols == c)
        if c >= 0 and len(hit):
            k = int(hit[0])
            if k == 0 and not mask[0]:
                k = -1
            if k >= 0 and mask[k]:
                X.append(obs), M.append(mask), A.append(k)
        sim.step_to(int(c))
    return (np.array(X, np.float32), np.array(M, bool), np.array(A, np.int64))


def collect(cfg, n_windows: int, dr: float, seed: int = 0, workers: int = 20):
    rng = np.random.default_rng(seed)
    a, b = split_range(cfg, "train")
    site = cfg["sites"]["train"][0]["name"]
    jobs = [(cfg, site, int(rng.integers(a, b - cfg["episode_len_s"])), 50_000 + seed * 10_000 + i, dr)
            for i in range(n_windows)]
    with Pool(workers) as p:
        parts = p.map(_collect, jobs)
    X, M, A = (np.concatenate([q[i] for q in parts]) for i in range(3))
    return X, M, A


def pretrain(model, X, M, A, epochs: int = 8, batch: int = 1024, lr: float = 1e-3, seed: int = 0):
    """Cross-entropy on the masked action distribution of the PPO policy (actor only)."""
    pol = model.policy
    opt = torch.optim.Adam(pol.parameters(), lr=lr)
    g = torch.Generator().manual_seed(seed)
    Xt, Mt, At = torch.as_tensor(X), torch.as_tensor(M), torch.as_tensor(A)
    n = len(Xt)
    hist = []
    for ep in range(epochs):
        perm = torch.randperm(n, generator=g)
        tot, acc = 0.0, 0.0
        for i in range(0, n, batch):
            idx = perm[i:i + batch]
            dist = pol.get_distribution(Xt[idx].to(pol.device), action_masks=Mt[idx].numpy())
            lp = dist.log_prob(At[idx].to(pol.device))
            loss = -lp.mean()
            opt.zero_grad()
            loss.backward()
            opt.step()
            tot += float(loss) * len(idx)
            acc += float((dist.distribution.probs.argmax(-1).cpu() == At[idx]).float().sum())
        hist.append((ep, tot / n, acc / n))
    return hist
