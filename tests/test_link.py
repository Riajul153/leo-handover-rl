"""Link model tests."""
import numpy as np

from leoho import link as L
from leoho.scenario import build_episode
from leoho.sim import Sim


def test_fspl_hand_calc():
    assert abs(L.fspl_db(1000.0, 2.0) - (60.0 + 20 * np.log10(2.0) + 92.45)) < 0.01


def test_snr_decreases_with_range(cfg):
    s = L.snr_db(np.linspace(400, 2000, 200), cfg["link"])
    assert np.all(np.diff(s) < 0)


def test_snr_sanity_ranges(cfg):
    zen = L.snr_db(550.0, cfg["link"])
    # slant range at the 25 deg mask for a 550 km shell
    Re, h, e = 6371.0, 550.0, np.radians(25)
    d = -Re * np.sin(e) + np.sqrt((Re * np.sin(e)) ** 2 + h * h + 2 * Re * h)
    edge = L.snr_db(d, cfg["link"])
    assert 12 <= zen <= 18 and 6 <= edge <= 12, (zen, edge)


def test_throughput_bounds(cfg):
    s = np.linspace(-20, 40, 500)
    r = L.throughput_mbps(s, cfg["link"])
    assert np.all(r >= 0) and np.all(np.diff(r) >= 0)
    assert r.max() <= cfg["link"]["bandwidth_mhz"] * cfg["link"]["eta_max_bps_hz"] + 1e-9


def test_handover_removes_five_percent(cfg, dhaka):
    ep = build_episode(cfg, dhaka, 3600, 0)
    sim = Sim(cfg, ep)
    t = sim.t
    k = int(np.flatnonzero(sim.mask[1:])[0]) + 1
    col = sim.slot_cols[k]
    sim.step(k)
    assert sim.log["ho"][0]
    assert abs(sim.log["mbps"][0] - 0.95 * ep.reff[t, col]) < 1e-9


def test_tr38821_sc9_calibration(cfg):
    """3GPP TR 38.821 Table 6.1.3.3-1, case SC9 (LEO-600, Set-1, handheld, S-band): FSPL 159.1 dB at 30 deg elevation,
    shadowing 3 dB + scintillation 2.2 dB -> CNR 6.6 dB. Our formula with the same losses must reproduce it."""
    Re, h, e = 6371.0, 600.0, np.radians(30)
    d = -Re * np.sin(e) + np.sqrt((Re * np.sin(e)) ** 2 + h * h + 2 * Re * h)
    assert abs(L.fspl_db(d, 2.0) - 159.1) < 0.1
    lk = dict(cfg["link"], extra_loss_db=3.0 + 2.2)
    assert abs(L.snr_db(d, lk) - 6.6) < 0.3
