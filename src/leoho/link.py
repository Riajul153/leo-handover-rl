"""Link and service model: FSPL, SNR, throughput, Doppler, satellite load, measurement noise.

All functions are vectorized NumPy and pure, so the environment, the offline optimum and the metrics share them.
"""
from __future__ import annotations

import numpy as np

C_M_S = 299_792_458.0
BOLTZMANN_DB = 228.6          # -10 log10(k) [dBW/K/Hz]


def fspl_db(d_km, f_ghz):
    """Free-space path loss, d in km and f in GHz."""
    return 20.0 * np.log10(d_km) + 20.0 * np.log10(f_ghz) + 92.45


def snr_db(d_km, link: dict):
    """Link-budget SNR (EIRP given as a density, so bandwidth cancels)."""
    return (link["eirp_density_dbw_per_mhz"] - 60.0 + link["ue_g_over_t_db_per_k"]
            - fspl_db(d_km, link["fc_ghz"]) - link["extra_loss_db"] + BOLTZMANN_DB)


def throughput_mbps(snr, link: dict):
    """Capped Shannon rate with an implementation gap Gamma. snr in dB; returns Mbit/s."""
    eff = np.log2(1.0 + 10.0 ** ((snr - link["impl_gap_db"]) / 10.0))
    return link["bandwidth_mhz"] * np.minimum(eff, link["eta_max_bps_hz"])


def r_max_mbps(link: dict) -> float:
    return float(link["bandwidth_mhz"] * link["eta_max_bps_hz"])


def doppler_hz(range_rate_km_s, fc_ghz):
    """f_D = -f_c * (range rate) / c; positive range rate (moving away) lowers the frequency."""
    return -fc_ghz * 1e9 * (np.asarray(range_rate_km_s) * 1e3) / C_M_S


def delay_ms(d_km):
    return np.asarray(d_km) * 1e3 / C_M_S * 1e3


def ou_load(rng: np.random.Generator, n_steps: int, n_sats: int, load_cfg: dict, dt: float = 1.0):
    """Per-satellite load: Ornstein-Uhlenbeck around `mean`, stationary std `stat_std`, correlation time `tau_s`,
    started from its stationary law, clipped to `clip`. Returns (n_steps, n_sats)."""
    if not load_cfg.get("enabled", True):
        return np.zeros((n_steps, n_sats), np.float32)
    mu, tau, sd = load_cfg["mean"], load_cfg["tau_s"], load_cfg["stat_std"]
    a = np.exp(-dt / tau)
    b = sd * np.sqrt(1.0 - a * a)
    x = np.empty((n_steps, n_sats))
    x[0] = mu + sd * rng.standard_normal(n_sats)
    eps = rng.standard_normal((n_steps - 1, n_sats))
    for t in range(1, n_steps):
        x[t] = mu + a * (x[t - 1] - mu) + b * eps[t - 1]
    lo, hi = load_cfg["clip"]
    return np.clip(x, lo, hi).astype(np.float32)


def interruption_fraction(handover_cfg: dict, dt_s: float = 1.0) -> float:
    """Fraction of one step's data lost to one handover (50 ms of a 1 s step = 5 %)."""
    return handover_cfg["interruption_ms"] / 1000.0 / dt_s
