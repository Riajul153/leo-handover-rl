# Running the handover policy as an xApp on an O-RAN testbed

Everything runs in software on one Ubuntu 24.04 machine (24 cores, 62 GB RAM). There is no RF hardware.

## 1. The testbed: components and interfaces

```
                 ┌──────────────────────── Near-RT RIC (FlexRIC) ─────────────────────────┐
                 │  xApp: KPM monitor (C)        xApp: RC handover (C, ours)              │
                 │  subscribes E2SM-KPM, 1 s     sends E2SM-RC CONTROL (style 3, action 1)│
                 └────────▲──────────────────────────────┬─────────────────────────────────┘
          E2 (E2SM-KPM)   │                              │ E2 (E2SM-RC)          ▲ UDP "HO 1 <pci>"
        ┌─────────────────┼───────────────┐              ▼                       │
        │                 │               │      ┌───────────────┐      ┌────────┴─────────────────┐
   ┌────┴────┐       ┌────┴────┐          │      │   gNB-CU      │      │ Policy xApp (Python)     │
   │  DU 1   │◄─F1──►│         │◄─────────┴──────│ (RRC, E2 agent│      │ live_ran_xapp.py         │
   │ PCI 0   │       │  F1     │                 │  patched)     │      │  ONNX RL policy, 1 Hz    │
   └────┬────┘       │         │                 └──────┬────────┘      │  + pass emulator         │
   ┌────┴────┐       │         │                        │ NG (N2/N3)    └──┬──────────┬────────────┘
   │  DU 2   │◄─F1──►│         │                 ┌──────┴────────┐         │ reads    │ telnet: channel gains
   │ PCI 1   │       └─────────┘                 │ Open5GS core  │   ephemeris.json    ▼
   └────┬────┘                                   │ AMF, SMF, UPF │   (rApp role)   ┌────────────┐
        │  RF simulator (IQ samples over TCP)    └───────────────┘                 │   OAI UE   │
        └────────────────────────────────────────────────────────────────────────►│  (nrUE)    │
                       per-DU channel model: rfsimu_channel_ue0 (DU1), ue1 (DU2)   └────────────┘
```

* **Open5GS 5G core** (AMF, SMF, UPF, ...): registers the UE and gives it a PDU session (IP 10.45.0.101).
* **OAI gNB split into CU + 2 DUs** (F1 interface between them). Each DU is one cell (PCI 0 and PCI 1, same carrier).
  The CU holds RRC; it decides and runs handovers between the DUs (an **F1 handover**, intra-CU inter-DU).
* **OAI nrUE** over the **RF simulator**: the radio is IQ samples exchanged over TCP. Each DU→UE link has its own
  channel model (AWGN with a configurable gain), which we change at runtime.
* **FlexRIC Near-RT RIC**. E2 nodes: CU, DU 1, DU 2. Service models: **E2SM-KPM** (measurements) and **E2SM-RC** (control).
* **Added components**:
  1. `xapp_rc_ho` (C, FlexRIC SDK): turns a request "hand over UE 1" into an **E2SM-RC RIC CONTROL REQUEST**.
  2. OAI E2 agent patch: the CU now supports **E2SM-RC Control Style 3 "Connected Mode Mobility Control", action 1
     "Handover Control"** (stock OAI only had Style 1 "Radio Bearer Control" / QoS flow mapping).
  3. `live_ran_xapp.py` (Python): the RL policy (ONNX) as an xApp, plus a pass emulator that makes the radio follow the
     satellites.

## 2. What happens every second (one decision)

1. **Pass on the radio.** The replayed Starlink pass says, for this second, the SNR of every visible satellite.
   The serving DU represents the serving satellite, the other DU the best neighbour satellite. The emulator sets each
   DU's downlink gain on the UE's channel model (`channelmod modify <id> ploss <gain>` on the UE's telnet port), so
   the UE really measures a signal that rises and falls like the satellite (OAI's 0 dB gives ~17 dB SINR; gain =
   satellite SNR - 17 dB).
2. **Observation.** The xApp builds the same 56-number observation the policy was trained on: serving + 5 best other
   satellites × (elevation, elevation rate, SNR, time to set, time since rise, Doppler, Doppler rate, load, valid) +
   2 handover-history features. Orbit features come from `ephemeris.json`, which plays the **rApp** role (orbit
   knowledge from the non-real-time side).
3. **Decision.** ONNX inference, 0.07 ms, with an action mask (only visible satellites). Output: stay, or hand over to
   satellite X.
4. **Action over E2.** On "hand over": the target DU first takes the target satellite's signal level (beam switch),
   then the xApp sends `HO 1 <target PCI>` to `xapp_rc_ho`, which sends the RIC CONTROL message through FlexRIC to the
   **CU's E2 agent** (E2SM-RC, header: style 3, action 1, UE ID; message: RAN parameter 1 "Target Primary Cell ID").
   The patched agent calls the CU's F1 handover routine: UE context setup on the target DU, RRC Reconfiguration to the
   UE, RRC Reconfiguration Complete from the UE on the new cell, release on the old DU. The RIC gets a CONTROL ACK.
5. **Verification.** The xApp reads the CU log ("handover for UE 1 ... complete!"), the E2SM-KPM stream (which DU now
   reports the UE) and the UE's measured SINR/RSRP, and logs all of it.

## 3. Results on the testbed (one 600 s pass, real time)

| Check | Result |
|---|---|
| Policy decisions identical to the offline simulator | **600 / 600** |
| Handovers decided by the policy, sent over **E2SM-RC**, completed on the RAN | **9 / 9** |
| RIC CONTROL round trip (xApp → RIC → CU → ACK) | 0.33 - 0.78 ms |
| Decision → handover complete (RRC) | 0.19 s |
| Serving-cell change seen by the RIC in E2SM-KPM | **9 / 9** |
| UE-measured SINR vs the satellite's simulated SNR | mean abs. difference 1.5 dB (tracks the level; per-second noise differs) |

Figure: `results/testbed/live_run_600s/live_run_timeline.png`. Log of every second: `results/testbed/live_run_600s/live_xapp_decisions.jsonl`.

## 4. Exactly what we changed (originals kept as `*.orig_leo`)

| Where | Change | Why |
|---|---|---|
| OAI `openair2/E2AP/RAN_FUNCTION/O-RAN/ran_func_rc.c` | + RC Control Style 3 / action 1 in the RAN function definition and in `write_ctrl_rc_sm` → `nr_HO_F1_trigger_telnet()` | E2SM-RC handover control did not exist in this OAI build |
| CU config `split_cu.conf` | `e2_agent` enabled | the CU (which owns handovers) was not an E2 node |
| UE start script `User_Equipment/run.sh` | `--telnetsrv` on port 9095 | to change the channel models at runtime |
| FlexRIC `examples/xApp/c/leo_rc_ho/` | new xApp `xapp_rc_ho` | to send E2SM-RC handover control |
| NIST scripts | `sudo -v` → `sudo -n true`; unattended copy `run_handover_scenario_bg.sh` | run without a terminal |
| Project | `xapp/live_ran_xapp.py`, `xapp/plot_live_run.py`, `testbed/*.sh`, `testbed/patches/` | the xApp, figure, scripts, patches |

## 5. How to run it

Prerequisite: the [NIST O-RAN-Testbed-Automation](https://github.com/usnistgov/O-RAN-Testbed-Automation) OpenAirInterface testbed installed under `~/oran/nist/`, with the changes in `testbed/patches/` applied (section 4).

```bash
cd leo-handover-rl
bash testbed/testbed_up.sh        # core + RIC + CU + 2 DUs + UE + KPM xApp (about 1-2 min)
bash testbed/run_live_xapp.sh     # starts the RC xApp, runs one 600 s pass in real time, draws the figure
bash testbed/testbed_down.sh      # stop everything
```

Options: `PERIOD=0.5` (2x speed), `STEPS=120` (short demo), `CHANNEL=0` (no pass on the radio),
`HO_VIA=telnet` (old path through the CU control port instead of E2SM-RC).

`xapp/dashboard.py` serves a small browser monitor of a live or recorded run (`python xapp/dashboard.py --help`).

**Known issue:** the OAI UE can abort after roughly 30 min of uptime (`*** buffer overflow detected ***` in
`User_Equipment/logs/ue1_stdout.txt`); the UE also hosts the RF-simulator link, so both DUs then exit. Fix:
`testbed_down.sh` then `testbed_up.sh` (about 2 min). 

Watching it live: `tail -f ~/oran/logs/xapp_rc_ho.log`,
`grep -a "E2 AGENT\]\[RC\]\|complete!" ~/oran/nist/OpenAirInterface_Testbed/Next_Generation_Node_B/logs/split_cu_stdout.txt`.

Rebuilding after a code change: `cd ~/oran/nist/OpenAirInterface_Testbed/Next_Generation_Node_B/openairinterface5g/cmake_targets/ran_build/build && ninja nr-softmodem`
(gNB, ~5 s incremental; stop the testbed first) and `cd .../Flexible-RIC/flexric/build && make xapp_rc_ho`.

## 6. What is real and what is emulated

Real: a 3GPP 5G stack (core, CU/DU split, UE) exchanging real NGAP/F1AP/RRC; a Near-RT RIC speaking E2AP with
E2SM-KPM and E2SM-RC; the handover procedure itself; the policy network running in real time.

Emulated / simplified:
* Two **terrestrial** cells stand for the current and next satellite beam; the 132 satellites of the pass are mapped
  onto them. The radio follows the pass in **signal level only**: no LEO propagation delay (2-6 ms), no Doppler shift
  or Doppler rate, no beam pattern.
* The policy's **inputs** come from the replayed pass (orbit features + per-satellite SNR/load), not from E2 KPM.
  In this FlexRIC/OAI build the KPM RSRP/MCS fields are not filled, so the UE's measured SINR is read from the UE log
  for verification only.
* The F1 handover is **intra-CU, inter-DU**. A real NTN would use inter-gNB (Xn/N2) or conditional handover
  (Rel-17 CHO with time/location triggers), where the RIC would configure CHO candidates rather than trigger HO directly.
* The "rApp" is a file, not a Non-RT RIC with A1.
* Open issue: user-plane ping/iperf through the UE does not pass yet (control plane, E2 and handover all work).

## 7. FAQ

* *Why E2SM-RC style 3?* It is the O-RAN-defined "Connected Mode Mobility Control" service; action 1 is "Handover
  Control". The xApp names the UE (header) and the target cell (RAN parameter "Target Primary Cell ID").
* *Why the CU?* RRC and the handover decision live in the CU; in a CU/DU split the DUs cannot move a UE between DUs.
* *Why patch OAI?* The stock E2 agent only implements RC control style 1 (QoS flow mapping). We added
  style 3 / action 1 and routed it to the CU's existing F1 handover routine.
* *Latency?* Decision 0.07 ms, RIC control round trip < 1 ms, RRC handover completed in ~0.2 s, well inside the 1 s
  near-RT loop. LEO one-way delay (2-6 ms) is not emulated here.
* *Why does RL not win with load?* With load the best rule already uses load with hysteresis; RL matches it with far
  fewer handovers. The remaining gap to the optimum comes from not knowing future load (the optimum does).
* *Next steps:* feed live E2 measurements into the observation; emulate LEO delay and Doppler on the radio
  (e.g. ZeroMQ channel emulator); conditional handover configured over E2SM-RC; multi-UE so that load becomes
  endogenous (multi-agent).
