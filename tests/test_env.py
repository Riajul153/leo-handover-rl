"""Environment tests."""
import numpy as np
from gymnasium.utils.env_checker import check_env

from leoho.env import HandoverEnv
from leoho.policies import oracle
from leoho.rollout import run_oracle
from leoho.scenario import build_episode, window_starts
from leoho.sim import RewardModel


def test_check_env(cfg, dhaka):
    check_env(HandoverEnv(cfg), skip_render_check=True)


def test_random_masked_steps_never_invalid(cfg, dhaka):
    env = HandoverEnv(cfg)
    rng = np.random.default_rng(0)
    env.reset(seed=0)
    for _ in range(10_000):
        m = env.action_masks()
        a = rng.choice(np.flatnonzero(m))
        _, _, term, trunc, _ = env.step(a)          # Sim raises on any invalid action
        if term or trunc:
            env.reset()


def test_reward_consistency(cfg, dhaka):
    R = RewardModel(cfg)
    for s in window_starts(cfg, "test", 5):
        ep = build_episode(cfg, dhaka, int(s), 11)
        sim, total = run_oracle(cfg, ep, R)
        assert abs(sum(sim.log["reward"]) - total) < 1e-6


def test_seeds_reproduce(cfg, dhaka):
    a = build_episode(cfg, dhaka, 5000, 3)
    b = build_episode(cfg, dhaka, 5000, 3)
    assert np.array_equal(a.obs_snr, b.obs_snr, equal_nan=True) and np.array_equal(a.load, b.load)
    e1, e2 = HandoverEnv(cfg), HandoverEnv(cfg)
    o1, _ = e1.reset(seed=42)
    o2, _ = e2.reset(seed=42)
    assert np.array_equal(o1, o2)
