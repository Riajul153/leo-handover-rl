"""Train MaskablePPO and keep the checkpoint that does best on the validation hours.

Usage: python -m leoho.train --seed 0 --load on --w_ho 0.5 --tag main
Outputs results/runs/<tag>/<cond>_whoX_seedS/: best.zip (best validation reward), last.zip, val_curve.csv,
config.yaml (copy of the run's config), tensorboard logs.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch
import yaml
from sb3_contrib import MaskablePPO
from sb3_contrib.common.wrappers import ActionMasker  # noqa: F401  (env exposes action_masks directly)
from stable_baselines3.common.callbacks import BaseCallback
from stable_baselines3.common.vec_env import SubprocVecEnv, VecMonitor

from .config import RESULTS, ROOT, load_config, with_overrides
from .env import HandoverEnv, site_data
from .scenario import build_episode, doppler_rate_p99, window_starts
from .sim import RewardModel, Sim


def dr_scale_for(cfg) -> float:
    """Doppler-rate observation scale = 99th percentile on training windows, cached per TLE file."""
    from .geometry import cache_dir
    p = cache_dir(cfg) / "doppler_rate_p99.json"
    if p.exists():
        return json.loads(p.read_text())["p99"]
    v = doppler_rate_p99(cfg, site_data(cfg, cfg["sites"]["train"][0]["name"]))
    p.write_text(json.dumps({"p99": v}))
    return v


def batch_rollout(cfg, eps, act_batch, R=None, dr_scale=1000.0, **simkw):
    """Run len(eps) episodes in lockstep with a batched policy act_batch(obs[B,d], masks[B,A]) -> actions[B]."""
    sims = [Sim(cfg, ep, R, dop_rate_scale=dr_scale, **simkw) for ep in eps]
    T = eps[0].T
    for _ in range(T):
        obs = np.stack([s.observe() for s in sims])
        masks = np.stack([s.mask for s in sims])
        acts = act_batch(obs, masks)
        for s, a in zip(sims, acts):
            s.step(int(a))
    return sims


def ppo_act(model):
    def f(obs, masks):
        a, _ = model.predict(obs, deterministic=True, action_masks=masks)
        return a
    return f


class ValCallback(BaseCallback):
    def __init__(self, cfg, run_dir: Path, every: int, eps, R, dr):
        super().__init__()
        self.cfg, self.dir, self.every, self.eps, self.R, self.dr = cfg, run_dir, every, eps, R, dr
        self.best, self.next, self.rows = -np.inf, 0, []

    def _on_step(self):
        if self.num_timesteps >= self.next:
            self.next += self.every
            sims = batch_rollout(self.cfg, self.eps, ppo_act(self.model), self.R, self.dr)
            v = float(np.mean([sum(s.log["reward"]) for s in sims]))
            ho = float(np.mean([sum(s.log["ho"]) for s in sims])) * 6.0
            self.rows.append((self.num_timesteps, v, ho, time.time()))
            self.logger.record("val/reward", v)
            self.logger.record("val/ho_per_h", ho)
            if v > self.best:
                self.best = v
                self.model.save(self.dir / "best.zip")
            with open(self.dir / "val_curve.csv", "w") as f:
                f.write("steps,val_reward,val_ho_per_h,time\n")
                f.writelines(f"{a},{b:.4f},{c:.2f},{d:.0f}\n" for a, b, c, d in self.rows)
        return True


def make_env(cfg, seed, w_ho, dr, rank):
    def _f():
        env = HandoverEnv(cfg, "train", w_ho=w_ho, dr_scale=dr)
        env.reset(seed=seed * 1000 + rank)
        return env
    return _f


def run_name(load_on, w_ho, seed, k=None, orbit=True, noise=None, bc=False):
    n = f"{'load' if load_on else 'geom'}_who{w_ho:g}"
    if bc:
        n += "_bc"
    if k:
        n += f"_K{k}"
    if not orbit:
        n += "_noorbit"
    if noise is not None:
        n += f"_noise{noise:g}"
    return n + f"_seed{seed}"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--load", choices=["on", "off"], default="on")
    ap.add_argument("--w_ho", type=float, default=None)
    ap.add_argument("--k", type=int, default=None)
    ap.add_argument("--no_orbit", action="store_true")
    ap.add_argument("--noise", type=float, default=None, help="SNR measurement noise sigma (dB) ablation")
    ap.add_argument("--steps", type=int, default=None)
    ap.add_argument("--n_envs", type=int, default=None)
    ap.add_argument("--device", default=None)
    ap.add_argument("--tag", default="main")
    ap.add_argument("--bc", action="store_true", help="behaviour-cloning warm start on the optimum")
    ap.add_argument("--bc_windows", type=int, default=400)
    ap.add_argument("--config", default=None)
    a = ap.parse_args(argv)

    over = {"load.enabled": a.load == "on"}
    if a.k:
        over["env.k_candidates"] = a.k
    if a.no_orbit:
        over["env.orbit_features"] = False
    if a.noise is not None:
        over["noise.snr_db_sigma"] = a.noise
    cfg = load_config(a.config, **over)
    tcfg = cfg["train"]
    w_ho = cfg["env"]["reward"]["w_ho"] if a.w_ho is None else a.w_ho
    cfg = with_overrides(cfg, **{"env.reward.w_ho": w_ho})
    steps = a.steps or tcfg["total_steps"]
    n_envs = a.n_envs or tcfg["n_envs"]
    run_dir = RESULTS / "runs" / a.tag / run_name(a.load == "on", w_ho, a.seed, a.k, not a.no_orbit, a.noise, a.bc)
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "config.yaml").write_text(yaml.safe_dump(cfg | {"run": vars(a)}, sort_keys=False))

    np.random.seed(a.seed)
    torch.manual_seed(a.seed)
    torch.set_num_threads(1)
    dr = dr_scale_for(cfg)
    venv = VecMonitor(SubprocVecEnv([make_env(cfg, a.seed, w_ho, dr, i) for i in range(n_envs)], start_method="fork"))
    model = MaskablePPO(
        "MlpPolicy", venv, n_steps=tcfg["n_steps"], batch_size=tcfg["batch_size"], gamma=tcfg["gamma"],
        gae_lambda=tcfg["gae_lambda"], learning_rate=tcfg["learning_rate"], ent_coef=tcfg["ent_coef"],
        clip_range=tcfg["clip_range"], policy_kwargs={"net_arch": list(tcfg["net_arch"])}, seed=a.seed,
        device=a.device or tcfg["device"], tensorboard_log=str(run_dir / "tb"), verbose=0)
    if a.bc:
        from .bc import collect, pretrain
        X, M, A = collect(cfg, a.bc_windows, dr, seed=a.seed)
        hist = pretrain(model, X, M, A, seed=a.seed)
        (run_dir / "bc.json").write_text(json.dumps({"samples": int(len(A)), "history": hist}))
    sd = site_data(cfg, cfg["sites"]["train"][0]["name"])
    starts = window_starts(cfg, "val", tcfg["val_windows"])
    val_eps = [build_episode(cfg, sd, int(s), 10_000 + i) for i, s in enumerate(starts)]
    cb = ValCallback(cfg, run_dir, tcfg["eval_every_steps"], val_eps, RewardModel(cfg, w_ho=w_ho), dr)
    t0 = time.time()
    model.learn(total_timesteps=steps, callback=cb, progress_bar=False)
    cb.next = 0
    cb._on_step()
    model.save(run_dir / "last.zip")
    (run_dir / "done.json").write_text(json.dumps({"steps": steps, "seconds": round(time.time() - t0),
                                                   "best_val_reward": cb.best, "dr_scale": dr}))
    venv.close()


if __name__ == "__main__":
    main()
