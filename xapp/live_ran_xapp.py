"""Policy xApp on the live O-RAN testbed (NIST OAI testbed: Open5GS + OAI CU/2 DUs/nrUE over RFsim + FlexRIC).

Every decision period (1 s = real time):
  1. Pass replay on the radio (--channel): the UE's downlink channel from each DU follows a real Starlink satellite of
     the replayed pass. The serving DU carries the serving satellite, the other DU the best neighbouring satellite.
     Their simulated SNRs become path-loss settings of the OAI RF-simulator channel models (UE telnet
     `channelmod modify <id> ploss <dB>`), so the UE really measures the pass (its SINR/RSRP rise and fall).
  2. The trained policy (ONNX, same PolicyXApp code as the offline prototype) decides stay / hand over, from orbit
     features (the rApp role: ephemeris file) and per-satellite SNR/load measurements of the pass.
  3. A handover is executed over O-RAN E2: the decision goes to the RC xApp (FlexRIC, UDP 127.0.0.1:36500), which
     sends a RIC CONTROL REQUEST, E2SM-RC Control Style 3 "Connected Mode Mobility Control", action 1
     "Handover Control", to the gNB-CU's E2 agent; the CU runs an F1 handover to the other DU
     (--ho_via telnet keeps the old path through the CU control port).
  4. The outcome is read from the CU log; the serving DU from the live E2SM-KPM stream (FlexRIC KPM monitor CSV);
     the UE's measured SINR/RSRP from the UE log.
"""
import argparse
import csv
import json
import re
import socket
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from policy_xapp import PolicyXApp  # noqa: E402


def last_kpm_row(path):
    try:
        with open(path, newline="", encoding="utf-8", errors="replace") as f:
            rows = list(csv.reader(f))
    except FileNotFoundError:
        return None
    if len(rows) < 2:
        return None
    hdr = rows[0]
    ue_rows = [r for r in rows[1:] if len(r) >= len(hdr) - 1 and r[hdr.index("UE ID")].strip()]
    if not ue_rows:
        return None
    r = dict(zip(hdr, ue_rows[-1]))
    return {"e2_node": r.get("E2 Node ID"), "DRB.UEThpDl_kbps": r.get("DRB.UEThpDl (kbps)"),
            "RRU.PrbTotDl_pct": r.get("RRU.PrbTotDl (%)")}


def ue_measured(ue_log):
    """Last SSB SINR / RSRP the UE printed (its own downlink measurement of the serving cell)."""
    try:
        with open(ue_log, "rb") as f:
            f.seek(0, 2)
            f.seek(max(0, f.tell() - 30000))
            txt = f.read().decode(errors="replace")
    except FileNotFoundError:
        return None
    m = re.findall(r"SINR (-?[\d.]+) dB RSRP (-?\d+) dBm", txt)
    return {"sinr_db": float(m[-1][0]), "rsrp_dbm": int(m[-1][1])} if m else None


class Telnet:
    def __init__(self, host, port):
        self.s = socket.create_connection((host, port), timeout=5)
        self.s.settimeout(0.2)
        self.drain()

    def drain(self):
        out = b""
        try:
            while True:
                d = self.s.recv(65536)
                if not d:
                    break
                out += d
        except (socket.timeout, BlockingIOError):
            pass
        return out.decode(errors="replace")

    def send(self, line):
        self.s.sendall((line + "\n").encode())


class CuLog:
    def __init__(self, path):
        self.p = Path(path)

    def size(self):
        return self.p.stat().st_size

    def wait_outcome(self, pos, ue=1, timeout=4.0):
        t0 = time.time()
        while time.time() - t0 < timeout:
            time.sleep(0.1)
            with open(self.p, "rb") as f:
                f.seek(pos)
                new = f.read().decode(errors="replace")
            if re.search(r"handover for UE %d/RNTI \w+ complete" % ue, new):
                return "complete", round(time.time() - t0, 2)
            if re.search(r"cannot trigger|Ongoing handover", new):
                return "rejected", round(time.time() - t0, 2)
            if "during HO" in new:
                return "aborted", round(time.time() - t0, 2)
        return "timeout", round(time.time() - t0, 2)


class RcXapp:
    """Client of xapp_rc_ho (FlexRIC): one UDP datagram -> one E2SM-RC Handover Control over E2."""
    def __init__(self, port=36500):
        self.s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.s.settimeout(5)
        self.addr = ("127.0.0.1", port)

    def handover(self, ue, target_pci):
        self.s.sendto(f"HO {ue} {target_pci}".encode(), self.addr)
        return self.s.recv(64).decode()


class PassChannel:
    """Two-beam pass emulation on the RF simulator: DU k's downlink gain follows the satellite assigned to DU k."""
    def __init__(self, ue_ip, port, models, ref_snr, lo, hi):
        self.t = Telnet(ue_ip, port)
        self.models = models  # {"DU:1": model id, "DU:2": model id}
        self.ref, self.lo, self.hi = ref_snr, lo, hi
        self.cur = {}

    def gain_for(self, snr_db):
        # OAI's ploss is a gain: 0 dB gives the testbed's baseline SINR (~ref_snr). Shift by (sat SNR - ref).
        return round(min(self.hi, max(self.lo, snr_db - self.ref)), 1)

    def set(self, du, snr_db):
        g = self.gain_for(snr_db) if snr_db is not None else self.lo
        if self.cur.get(du) != g:
            self.t.send(f"channelmod modify {self.models[du]} ploss {g}")
            self.cur[du] = g
        return g

    def reset(self):
        for du, m in self.models.items():
            self.t.send(f"channelmod modify {m} ploss 0")
        time.sleep(0.3)
        self.t.drain()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--onnx", default="xapp/policy.onnx")
    ap.add_argument("--trace", default="xapp/trace")
    ap.add_argument("--dr", type=float, required=True, help="Doppler-rate scale used in training (dr_scale)")
    ap.add_argument("--period", type=float, default=1.0, help="wall-clock seconds per decision (1.0 = real time)")
    ap.add_argument("--steps", type=int, default=600)
    ap.add_argument("--kpm_csv", required=True, help="FlexRIC KPM monitor CSV (KPI_Metrics.csv)")
    ap.add_argument("--cu_log", required=True, help="CU stdout log (handover outcomes)")
    ap.add_argument("--ue_log", required=True, help="UE stdout log (UE-measured SINR/RSRP)")
    ap.add_argument("--ho_via", choices=["rc", "telnet"], default="rc")
    ap.add_argument("--rc_port", type=int, default=36500)
    ap.add_argument("--cu", default="127.0.0.1:9099", help="CU telnet (only for --ho_via telnet)")
    ap.add_argument("--channel", action="store_true", help="replay the pass on the RF-simulator channels")
    ap.add_argument("--ue_telnet", default="10.201.0.6:9095")
    ap.add_argument("--du_models", default="DU:1=2,DU:2=3", help="UE channel-model id per DU")
    ap.add_argument("--ref_snr", type=float, default=17.0, help="testbed SINR at ploss 0 dB")
    ap.add_argument("--gain_lo", type=float, default=-25.0)
    ap.add_argument("--gain_hi", type=float, default=5.0)
    ap.add_argument("--out", default="results/testbed/live_xapp_decisions.jsonl")
    a = ap.parse_args()

    x = PolicyXApp(a.onnx, json.load(open(f"{a.trace}/ephemeris.json")), dop_rate_scale=a.dr)
    cu_log = CuLog(a.cu_log)
    rc = RcXapp(a.rc_port) if a.ho_via == "rc" else None
    cu_tel = Telnet(*a.cu.split(":")[0:1], int(a.cu.split(":")[1])) if a.ho_via == "telnet" else None
    chan = None
    if a.channel:
        host, port = a.ue_telnet.split(":")
        models = {k: int(v) for k, v in (kv.split("=") for kv in a.du_models.split(","))}
        chan = PassChannel(host, int(port), models, a.ref_snr, a.gain_lo, a.gain_hi)

    live = last_kpm_row(a.kpm_csv)
    serving_du = (live or {}).get("e2_node") or "DU:1"
    other = {"DU:1": "DU:2", "DU:2": "DU:1"}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    n_ho, outcomes, du_seq = 0, {}, [(0, serving_du)]
    with open(a.out, "w") as out, open(f"{a.trace}/kpm.jsonl") as stream:
        for i, line in enumerate(stream):
            if i >= a.steps:
                break
            tic = time.time()
            ind = json.loads(line)
            snr = {m["cell"]: m["L1M.SS-SINR"] for m in ind["meas"]}
            if x.serving is None and ind.get("serving_cell_at_start") is not None:
                x.serving = ind["serving_cell_at_start"]
            # radio follows the pass: serving DU <- serving satellite, other DU <- best neighbour satellite
            rec_ch = None
            if chan:
                nb = max((c for c in snr if c != x.serving), key=lambda c: snr[c], default=None)
                g_s = chan.set(serving_du, snr.get(x.serving))
                g_o = chan.set(other[serving_du], snr.get(nb))
                rec_ch = {"serving_du": serving_du, "serving_sat": x.serving, "neighbour_sat": nb,
                          "gain_db": {serving_du: g_s, other[serving_du]: g_o}}
            prev = x.serving
            d = x.decide(ind)
            rec = {"wall": round(tic, 3), **d}
            pr = [float(v) for v in x.last_probs]
            rec["policy"] = {"p_stay": round(pr[0], 4), "p_switch": round(1.0 - pr[0], 4),
                             "options": sum(1 for s_ in x.last_slots if s_ is not None)}
            if d["action"] == "handover":
                n_ho += 1
                if chan:  # the target beam carries the target satellite just before the handover
                    chan.set(other[serving_du], snr.get(d["target_cell"]))
                pos = cu_log.size()
                if rc:
                    reply = rc.handover(1, 1 if other[serving_du] == "DU:2" else 0)
                    via = {"path": "E2SM-RC style 3 action 1 via FlexRIC", "xapp_reply": reply}
                else:
                    cu_tel.send("ci trigger_f1_ho 1")
                    via = {"path": "CU telnet ci trigger_f1_ho"}
                status, secs = cu_log.wait_outcome(pos)
                outcomes[status] = outcomes.get(status, 0) + 1
                if status == "complete":
                    serving_du = other[serving_du]
                    du_seq.append((d["t"], serving_du))
                rec["ran_action"] = {**via, "outcome": status, "seconds": secs, "from_sat": prev}
            rec["channel"] = rec_ch
            rec["live_kpm"] = last_kpm_row(a.kpm_csv)
            rec["ue_measured"] = ue_measured(a.ue_log)
            if rec["ue_measured"] and x.serving in snr:
                rec["ue_measured"]["sim_snr_serving_sat"] = round(snr[x.serving], 2)
            out.write(json.dumps(rec) + "\n")
            out.flush()
            if d["action"] == "handover" or i % 30 == 0:
                um = rec["ue_measured"] or {}
                print(f"t={d['t']:4d} {d['action']:8s} sat={x.serving} du={serving_du} "
                      f"kpm_du={(rec['live_kpm'] or {}).get('e2_node')} ue_sinr={um.get('sinr_db')} "
                      f"sim_snr={um.get('sim_snr_serving_sat')} {rec.get('ran_action', {}).get('outcome', '')}",
                      flush=True)
            time.sleep(max(0.0, a.period - (time.time() - tic)))
    if chan:
        chan.reset()
    summ = {"decisions": min(i + 1, a.steps), "policy_handovers": n_ho, "ran_handover_outcomes": outcomes,
            "ho_via": a.ho_via, "channel_replay": a.channel, "serving_du_sequence": du_seq}
    Path(a.out).with_suffix(".summary.json").write_text(json.dumps(summ, indent=1))
    print(json.dumps(summ))


if __name__ == "__main__":
    main()
