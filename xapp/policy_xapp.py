"""Minimal policy xApp: KPM-like indications in, RC-style handover decisions out (standalone; no leoho import).

Every second it joins the indication (measured SINR, PRB usage per candidate cell) with the ephemeris (orbit
features an rApp would provide), builds the same observation the policy was trained on, applies the action mask,
runs the ONNX policy and logs the decision. Input: a JSONL file, or UDP datagrams with --udp PORT.
"""
import argparse
import json
import socket
import time

import numpy as np
import onnxruntime as ort


class PolicyXApp:
    def __init__(self, onnx_path, ephemeris, k=5, dop_rate_scale=1000.0, orbit_features=True):
        self.sess = ort.InferenceSession(onnx_path)
        self.eph = {s["t"]: {int(c): v for c, v in s["sats"].items()} for s in ephemeris["steps"]}
        self.K, self.dr, self.orbit = k, dop_rate_scale, orbit_features
        self.serving, self.last_ho, self.hos = None, -10_000, []

    def observe(self, ind):
        t = ind["t"]
        if ind.get("serving_cell_at_start") is not None and self.serving is None:
            self.serving = ind["serving_cell_at_start"]
        eph = self.eph[t]
        meas = {m["cell"]: m for m in ind["meas"]}
        up = [c for c in eph if c in meas]
        others = sorted([c for c in up if c != self.serving], key=lambda c: -eph[c][0])[: self.K]
        slots = [self.serving if self.serving in eph else None] + others + [None] * (self.K - len(others))
        mask = np.array([slots[0] is not None] + [s is not None for s in slots[1:]])
        if not mask.any():
            mask[0] = True
        f = np.zeros((self.K + 1, 9), np.float32)
        for i, c in enumerate(slots):
            if c is None or c not in eph:
                continue
            el, elr, tts, tsr, dop, dopr = eph[c]
            f[i] = (el / 90, elr, meas[c]["L1M.SS-SINR"] / 20, tts / 300 if self.orbit else 0,
                    tsr / 300 if self.orbit else 0, dop / 50e3, dopr / self.dr, meas[c]["RRU.PrbUsedDl"] / 100, 1)
        recent = sum(1 for x in self.hos if t - x < 60)
        g = np.array([min(t - self.last_ho, 600) / 60, recent / 10], np.float32)
        return np.concatenate([f.ravel(), g])[None], mask, slots

    def decide(self, ind):
        obs, mask, slots = self.observe(ind)
        logits = self.sess.run(None, {"obs": obs})[0][0]
        a = int(np.argmax(np.where(mask, logits, -np.inf)))
        z = np.where(mask, logits, -np.inf)
        self.last_probs = np.exp(z - z.max()) / np.exp(z - z.max()).sum()  # masked softmax (logging only)
        self.last_slots = slots
        t = ind["t"]
        if a == 0:
            msg = {"t": t, "ue": ind["ue"], "action": "stay", "serving_cell": self.serving}
        else:
            msg = {"t": t, "ue": ind["ue"], "action": "handover", "source_cell": self.serving, "target_cell": slots[a]}
            self.serving, self.last_ho = slots[a], t
            self.hos.append(t)
        return msg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--onnx", default="xapp/policy.onnx")
    ap.add_argument("--trace", default="xapp/trace")
    ap.add_argument("--udp", type=int, default=0, help="listen for indications on this UDP port instead of a file")
    ap.add_argument("--dr", type=float, required=True, help="Doppler-rate scale used in training (dr_scale)")
    ap.add_argument("--out", default="xapp/trace/decisions.jsonl")
    a = ap.parse_args()
    eph = json.load(open(f"{a.trace}/ephemeris.json"))
    x = PolicyXApp(a.onnx, eph, dop_rate_scale=a.dr)
    tic = time.perf_counter()
    n = 0
    with open(a.out, "w") as out:
        if a.udp:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.bind(("127.0.0.1", a.udp))
            while True:
                data, _ = sock.recvfrom(1 << 20)
                if data == b"END":
                    break
                out.write(json.dumps(x.decide(json.loads(data))) + "\n")
                n += 1
        else:
            for line in open(f"{a.trace}/kpm.jsonl"):
                out.write(json.dumps(x.decide(json.loads(line))) + "\n")
                n += 1
    dt = time.perf_counter() - tic
    print(f"{n} decisions, {sum(1 for _ in open(a.out) if 'handover' in _)} handovers, "
          f"{dt / max(n, 1) * 1e3:.2f} ms per decision -> {a.out}")


if __name__ == "__main__":
    main()
