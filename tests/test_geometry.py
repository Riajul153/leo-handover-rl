"""Geometry tests (run on the cached geometry)."""
import numpy as np
from skyfield.api import wgs84

from leoho import link as L
from leoho.geometry import load_geometry, load_report
from leoho.tle import load_tles, timescale


def test_overhead_range_matches_altitude(cfg):
    df = load_geometry(cfg, "Dhaka")
    row = df.loc[df["elev_deg"].idxmax()]
    assert row["elev_deg"] > 80
    ts = timescale()
    sat = {s.model.satnum: s for s in load_tles(cfg["tle_file"], ts)}[int(row["sat_id"])]
    rep = load_report(cfg)
    t0 = ts.utc(*[int(x) for x in rep["t0_utc"][:13].replace("T", "-").split("-")])
    t = ts.tt_jd(t0.tt + float(row["t"]) / 86400)
    alt = wgs84.height_of(sat.at(t)).km
    assert abs(row["range_km"] - alt) / alt < 0.02


def test_zenith_delay():
    assert 1.80 <= L.delay_ms(550.0) <= 1.86          # ~1.8 ms for a ~550 km satellite


def test_range_rate_sign_and_zero_crossing(cfg):
    df = load_geometry(cfg, "Dhaka")
    bad, n = 0, 0
    for _, g in list(df.groupby("pass_id"))[:400]:
        if len(g) < 60 or g["t_since_rise_s"].iloc[0] > 2 or g["t_to_set_s"].iloc[-1] > 2:
            continue                                   # full passes only
        n += 1
        rr, el, t = g["range_rate_km_s"].to_numpy(), g["elev_deg"].to_numpy(), g["t"].to_numpy()
        zc = t[np.argmin(np.abs(rr))]
        if not (rr[0] < 0 < rr[-1] and abs(zc - t[np.argmax(el)]) <= 5):
            bad += 1
    assert n > 50 and bad == 0


def test_doppler_bound(cfg):
    df = load_geometry(cfg, "Dhaka")
    fd = np.abs(L.doppler_hz(df["range_rate_km_s"].to_numpy(), cfg["link"]["fc_ghz"]))
    assert fd.max() <= cfg["link"]["fc_ghz"] * 1e9 * 7.8 / 299_792.458


def test_visibility_almost_always(cfg, dhaka):
    vis = dhaka.visible_count()[: 86400]
    assert (vis >= 1).mean() > 0.99, np.bincount(vis)


def test_pass_durations_minutes(cfg):
    df = load_geometry(cfg, "Dhaka")
    g = df.groupby("pass_id")
    dur = (g["t_since_rise_s"].first() + g["t_to_set_s"].first()).to_numpy()
    assert 60 < np.median(dur) < 600
