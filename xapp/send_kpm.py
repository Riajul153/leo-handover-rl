"""Stream a KPM-like trace to the policy xApp over UDP (one indication per period), like an E2 KPM subscription."""
import argparse
import json
import socket
import time


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--trace", default="xapp/trace")
    ap.add_argument("--port", type=int, default=36421)
    ap.add_argument("--period", type=float, default=1.0, help="seconds between indications (1.0 = real time)")
    a = ap.parse_args()
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    t0 = time.perf_counter()
    for i, line in enumerate(open(f"{a.trace}/kpm.jsonl")):
        while time.perf_counter() < t0 + i * a.period:
            time.sleep(0.0005)
        s.sendto(line.encode(), ("127.0.0.1", a.port))
    time.sleep(0.2)
    s.sendto(b"END", ("127.0.0.1", a.port))


if __name__ == "__main__":
    main()
