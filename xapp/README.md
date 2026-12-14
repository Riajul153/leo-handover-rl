# Policy xApp

The trained policy, packaged the way a Near-RT RIC xApp would run it.

| File | Purpose |
|---|---|
| `export_onnx.py` | Export the MaskablePPO actor to ONNX and check its logits against PyTorch. |
| `make_trace.py` | Replay one test window from the simulator as KPM-like indications (one JSON line per second) plus an ephemeris file with the orbit features. |
| `policy_xapp.py` | Offline xApp: reads the indication stream (file or UDP), builds the observation, runs the ONNX policy with the action mask and logs one RC-style control message per decision. |
| `run_demo.sh`, `send_kpm.py` | Run the offline loop end to end over UDP. |
| `check_consistency.py` | Check that the xApp's decisions equal the simulator's decisions on the same pass. |
| `live_ran_xapp.py` | The version used on the O-RAN testbed. It sends each handover to the E2SM-RC xApp (`testbed/patches/xapp_rc_ho.c`) and sets the radio channel so the UE follows the pass. See `docs/testbed.md`. |
| `plot_live_run.py`, `dashboard.py` | Timeline figure and a small browser monitor for a live or recorded run. |

Measurement names follow 3GPP TS 28.552 as used by E2SM-KPM (for example `L1M.SS-SINR`, `RRU.PrbUsedDl`). In the
offline replay their values come from the simulator.
