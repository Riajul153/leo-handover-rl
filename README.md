# LEO satellite handover with reinforcement learning, run as an O-RAN xApp

A ground user in Dhaka is served by the Starlink constellation. Each satellite stays above the user for only a few
minutes, so every second the user has to decide whether to stay on its satellite or hand over to another one.
Too few handovers leave it on a weak, low-elevation link; too many interrupt the data.

This repository:

1. simulates that decision with the real Starlink orbits and a 3GPP TR 38.821 S-band link budget,
2. trains a MaskablePPO policy and compares it with standard handover rules and with an exact offline optimum,
3. runs the trained policy as an xApp on a software O-RAN testbed (OpenAirInterface + FlexRIC), where its handover
   decisions are sent over E2 (E2SM-RC) and executed by the RAN.

## Results

**Simulation.** 10,600 Starlink satellites from one CelesTrak TLE download, 200 held-out 10-minute windows per test
set, 5 training seeds. Reward difference per 600 s episode, RL minus the best rule (chosen on validation hours), with
95 % paired bootstrap confidence intervals:

| Setting | RL vs best rule | Gap to optimum closed | Handovers per hour (RL vs best rule) |
|---|---|---|---|
| Orbit geometry only, Dhaka | +2.2 [+2.0, +2.4] | 46 % | 87 vs 109 |
| Orbit geometry only, Baltimore | +4.1 [+3.9, +4.2] | 49 % | 105 vs 150 |
| Orbit geometry only, Chattogram | +1.7 [+1.5, +1.8] | 34 % | 88 vs 106 |
| Orbit geometry only, Dhaka next day | +2.2 [+2.0, +2.3] | 41 % | 88 vs 112 |
| With satellite load, Dhaka | -0.5 [-1.3, +0.2] | none | 92 vs 127 |
| With satellite load, EIRP -3 dB | +3.7 [+3.2, +4.3] | 20 % | |

On geometry alone the policy beats every rule at every site. When satellite load matters it ties the best
load-aware rule while making about 28 % fewer handovers. All tables: [`results/tables/metrics.md`](results/tables/metrics.md).

![Throughput against handover rate](results/figures/fig3_tradeoff.png)

**O-RAN testbed.** One 600 s Starlink pass replayed in real time, one decision per second:

| Check | Result |
|---|---|
| Decisions identical to the offline simulator | 600 / 600 |
| Handovers sent over E2SM-RC and completed by the RAN | 9 / 9 |
| RIC control round trip | 0.33 to 0.78 ms |
| Decision to RRC handover complete | 0.19 s |

The setup, the OpenAirInterface changes and how to run it are in [`docs/testbed.md`](docs/testbed.md); logs and the
timeline figure are in [`results/testbed/`](results/testbed/).

## Model

* **Orbits.** Starlink TLEs from CelesTrak, propagated with Skyfield (SGP4). Satellites with TLE epochs more than
  3 days from the start time are dropped, and only the 450 to 600 km shells are kept. 48 h at 1 s steps; hours 0-16
  train, 16-20 validation, 20-24 test, and the next day as a second test set.
* **Link.** 3GPP TR 38.821 LEO-600 S-band, handheld terminal: EIRP density 34 dBW/MHz, G/T -31.6 dB/K, 2 GHz,
  30 MHz, 3 dB extra loss, 25 degree elevation mask. Throughput is 30 MHz x min(log2(1 + SNR/Gamma), 5) with
  Gamma = 3 dB. A unit test reproduces TR 38.821 calibration case SC9.
* **Load and noise.** Each satellite's load follows an Ornstein-Uhlenbeck process in [0.1, 0.9]; the user gets
  R(1 - load). Policies see SNR and load with measurement noise; rewards use the true values.
* **Reward.** r = R_eff / R_max - 0.5 * handover - 5 * outage, where a handover also removes 50 ms of data. The
  environment, the rules, the optimum and the metrics all use this same function (`src/leoho/sim.py`).
* **Rules.** Max elevation, 3GPP A3 (offset and time-to-trigger sweep), stay until lost, max remaining visibility,
  and, with load, max effective throughput with hysteresis. Each sees the same observation as the policy.
* **Offline optimum.** An exact dynamic program (Viterbi) over all visible satellites with the true future SNR and
  load. It is an upper bound, not a policy.
* **RL.** MaskablePPO, MLP [256, 256], 3 M steps. The observation is 56 numbers: the serving satellite and the 5
  highest other satellites, each with elevation, elevation rate, measured SNR, time to set, time since rise,
  Doppler, Doppler rate, measured load and a valid flag, plus 2 handover-history features. Invalid actions are
  masked. The checkpoint with the best validation reward is kept.

## Running

Python 3.12, CPU only.

```bash
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
bash scripts/download_tle.sh      # once; CelesTrak refuses repeated downloads within about 2 h
bash scripts/run_all.sh           # geometry, tests, training, evaluation, tables, figures (3-4 h on 24 threads)
```

Single steps (all read `configs/default.yaml`; set `LEOHO_CONFIG=<file>` to use another config):

```bash
export PYTHONPATH=src
.venv/bin/python -c "from leoho.geometry import build_cache; build_cache()"   # geometry cache
.venv/bin/python -m pytest -q tests                                           # tests
.venv/bin/python -m leoho.train --seed 0 --load on                            # one policy
P=4 bash scripts/train_all.sh                                                 # all policies
.venv/bin/python -m leoho.evaluate                                            # paired evaluation
.venv/bin/python -m leoho.summarize                                           # tables with bootstrap CIs
.venv/bin/python -m leoho.plots                                               # figures
```

The raw TLE file is not committed; `scripts/download_tle.sh` fetches it. Download time and satellite counts are
written to `data/cache/<tle>/geometry_report.json`.

## Layout

```text
configs/default.yaml      all parameters
src/leoho/
  tle.py                  load TLEs, drop stale epochs, keep the 450-600 km shells
  geometry.py             passes and per-second elevation, range and rates, cached to Parquet
  link.py                 path loss, SNR, throughput, Doppler, satellite load
  scenario.py             train/validation/test windows, per-episode arrays with measurement noise
  sim.py                  shared reward and step logic, observation, action mask
  env.py                  Gymnasium environment
  policies/baselines.py   handover rules
  policies/oracle.py      offline optimum (dynamic program)
  train.py, evaluate.py, summarize.py, plots.py
tests/                    geometry, link budget, environment and optimum tests
xapp/                     ONNX export and the policy xApp (offline replay and live testbed versions)
testbed/                  scripts and OpenAirInterface / FlexRIC patches for the O-RAN testbed
docs/testbed.md           testbed architecture and instructions
results/                  figures, tables, testbed logs
```

## Limitations

* One user, and the satellite load is synthetic: the user's choice does not change it.
* The link budget uses beam-peak EIRP with no antenna pattern, interference or scintillation in the default
  configuration (hence the EIRP -3 dB run).
* On the testbed, two terrestrial cells stand for the current and next satellite beam, and the radio follows the
  pass in signal level only, without LEO delay or Doppler. User-plane traffic through the UE does not pass yet;
  registration, E2 and handovers work.

## License

The code in this repository is released under the MIT License (see `LICENSE`). The files in `testbed/patches/`
modify OpenAirInterface and FlexRIC and are subject to those projects' licenses.
