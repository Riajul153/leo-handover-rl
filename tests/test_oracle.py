"""Offline optimum tests."""
import numpy as np

from leoho.config import with_overrides
from leoho.policies import baselines as B
from leoho.policies import oracle
from leoho.rollout import run_oracle, run_policy
from leoho.scenario import Episode, build_episode, window_starts
from leoho.sim import RewardModel


def _toy(reff, vis):
    T, N = reff.shape
    z = np.zeros((T, N))
    return Episode(site="toy", start_s=0, sat_ids=np.arange(N), vis=vis, elev=np.where(vis, 45.0, -90.0), elev_rate=z,
                   range_km=np.where(vis, 800.0, np.nan), range_rate=z, t_since_rise=z, t_to_set=z,
                   snr=np.where(vis, 10.0, np.nan), thr=reff, load=z, reff=reff, doppler=z, doppler_rate=z,
                   obs_snr=np.where(vis, 10.0, np.nan), obs_load=z)


def test_hand_built_instance(cfg):
    # 3 satellites, 10 steps. Sat 0 good for t<5 then sets; sat 1 mediocre all along; sat 2 rises at t=4, best after.
    T = 10
    vis = np.zeros((T, 3), bool)
    vis[:5, 0] = True
    vis[:, 1] = True
    vis[4:, 2] = True
    reff = np.zeros((T, 3))
    reff[:5, 0] = 150.0
    reff[:, 1] = 30.0
    reff[4:, 2] = 120.0
    ep = _toy(reff, vis)
    R = RewardModel(cfg, w_ho=0.5)
    total, path = oracle.solve(ep, R, s0=0)
    # stay on 0 for t=0..4 (1.0 each), switch to 2 at t=5: 0.8*0.95 - 0.5, then 0.8 for t=6..9
    expect = 5 * 1.0 + (0.8 * 0.95 - 0.5) + 4 * 0.8
    assert list(path) == [0] * 5 + [2] * 5
    assert abs(total - expect) < 1e-9


def test_optimum_beats_every_baseline(cfg, dhaka):
    R = RewardModel(cfg)
    for s in window_starts(cfg, "val", 6):
        ep = build_episode(cfg, dhaka, int(s), int(s))
        _, opt = run_oracle(cfg, ep, R)
        for fam in B.sweep(cfg, True).values():
            for p in fam:
                assert opt >= sum(run_policy(cfg, ep, p, R).log["reward"]) - 1e-9, p.name


def test_extreme_handover_weights(cfg, dhaka):
    ep = build_episode(cfg, dhaka, int(window_starts(cfg, "val", 3)[1]), 5)
    # w_ho huge: the optimum makes the MINIMUM number of handovers. This is close to "only forced handovers";
    # precisely, the minimum count equals that of the forced-only greedy (stay until the serving satellite sets, then
    # take the visible satellite that stays up longest - optimal for interval covering). Among equally minimal paths
    # the optimum may pick an earlier, better switch, so we compare counts.
    sim, _ = run_oracle(cfg, ep, RewardModel(cfg, w_ho=1e6))
    s = sim_greedy = int(np.flatnonzero(ep.vis[0])[np.argmax(ep.elev[0, ep.vis[0]])])
    n_greedy = 0
    for t in range(ep.T):
        if not ep.vis[t, s]:
            v = np.flatnonzero(ep.vis[t])
            s = int(v[np.argmax(ep.t_to_set[t, v])])
            n_greedy += 1
    assert sim_greedy >= 0 and sum(sim.log["ho"]) == n_greedy
    c0 = with_overrides(cfg, **{"handover.interruption_ms": 0})
    R0 = RewardModel(c0, w_ho=0.0)
    sim, _ = run_oracle(c0, ep, R0)
    stay, _, _ = R0.tables(ep)
    best = np.where(ep.vis, stay, -np.inf).max(1)
    got = np.asarray(sim.log["reward"])
    assert np.allclose(got, best)                                 # always serves the best-reward satellite
