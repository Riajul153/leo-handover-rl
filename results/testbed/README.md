# O-RAN testbed results

Full explanation, architecture and how-to: [`docs/testbed.md`](../../docs/testbed.md). Scripts: `../../testbed/`.

**Stack** (software only): NIST O-RAN-Testbed-Automation (`OpenAirInterface_Testbed`, two-DU handover scenario):
Open5GS 5G core, OAI gNB as one CU + two DUs (F1), one OAI nrUE over the RF simulator, FlexRIC Near-RT RIC with the
E2SM-KPM monitor xApp; plus our RC handover xApp (`xapp_rc_ho`, E2SM-RC) and the policy xApp (`xapp/live_ran_xapp.py`).

## Stack checks

| Check | Result | Evidence |
|---|---|---|
| UE registers, PDU session up | yes: UE 1, IP 10.45.0.101 | `logs/ue_pdu_session.txt` |
| ping / iperf3 through the UE tunnel | **no** (ICMP leaves the UE tun but never reaches GTP-U) | open issue |
| E2 setup with the RIC | yes: CU, DU 1 and DU 2 are E2 nodes; E2SM-KPM and E2SM-RC accepted | `logs/flexric.txt` |
| KPM xApp reports at regular intervals | yes, once per second | `logs/kpm_ue_metrics.csv` |

## Live run (`live_run_600s/`)

One 600 s Starlink pass (Dhaka, test window 37, 132 satellites), real time (1 decision/s), MaskablePPO policy
(load on, seed 0, trained from scratch) in ONNX.

| Check | Result |
|---|---|
| Policy decisions identical to the offline simulator on the same pass | **600/600** |
| Handovers executed over **E2SM-RC** (Control Style 3 "Connected Mode Mobility Control", action 1 "Handover Control") and completed on the RAN | **9/9** |
| RIC CONTROL round trip / decision to RRC handover complete | 0.33-0.78 ms / 0.19 s |
| Serving-cell change seen in the live E2SM-KPM stream | **9/9** |
| Pass replayed on the radio: UE-measured SINR vs the serving satellite's simulated SNR | mean abs. difference 1.5 dB |

Figure: `live_run_600s/live_run_timeline.png`.

## What was emulated, and what was not

* Two terrestrial cells stand for the current and next satellite beam; the radio follows the pass in signal level only
  (no LEO delay, no Doppler, no beam pattern).
* Policy inputs come from the replayed pass (orbit features: rApp role, ephemeris file; per-satellite SNR/load), not
  from E2 KPM (whose RSRP/MCS fields are empty in this build). The UE's measured SINR is logged for verification.
* Handover type: F1, intra-CU inter-DU. The E2SM-RC handover control was added to OAI's E2 agent in this project
  (`testbed/patches/`); stock OAI only implements RC control style 1.
* No Non-RT RIC / A1.
