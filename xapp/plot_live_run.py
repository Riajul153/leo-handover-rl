"""Timeline figure of one live testbed run (xapp/live_ran_xapp.py output)."""
import argparse
import json

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default="results/testbed/live_xapp_decisions.jsonl")
    ap.add_argument("--out", default="results/testbed/live_run_timeline.png")
    a = ap.parse_args()
    R = [json.loads(l) for l in open(a.run)]
    t = [r["t"] for r in R]
    sim = [((r.get("ue_measured") or {}).get("sim_snr_serving_sat")) for r in R]
    ue = [((r.get("ue_measured") or {}).get("sinr_db")) for r in R]
    g = {du: [((r.get("channel") or {}).get("gain_db") or {}).get(du) for r in R] for du in ("DU:1", "DU:2")}
    kpm = [{"DU:1": 1, "DU:2": 2}.get((r.get("live_kpm") or {}).get("e2_node")) for r in R]
    srv = [{"DU:1": 1, "DU:2": 2}.get((r.get("channel") or {}).get("serving_du")) for r in R]
    ho = [(r["t"], (r.get("ran_action") or {}).get("outcome")) for r in R if r["action"] == "handover"]

    fig, ax = plt.subplots(3, 1, figsize=(11, 7.5), sharex=True, gridspec_kw={"height_ratios": [2.2, 1.4, 1]})
    ax[0].plot(t, sim, color="#1f77b4", lw=1.6, label="simulated SNR of the serving Starlink satellite")
    ax[0].plot(t, ue, color="#d62728", lw=1.2, alpha=0.85, label="SINR measured by the 5G UE (live RAN)")
    ax[0].set_ylabel("dB")
    ax[0].legend(loc="lower left", fontsize=9)
    ax[0].set_title("Live O-RAN testbed: Starlink pass replayed on the radio, RL policy hands over via E2SM-RC")
    for du, c in (("DU:1", "#2ca02c"), ("DU:2", "#9467bd")):
        ax[1].step(t, g[du], where="post", color=c, label=f"{du} downlink gain (RF-simulator channel)")
    ax[1].set_ylabel("gain (dB)")
    ax[1].legend(loc="lower left", fontsize=9)
    ax[2].step(t, srv, where="post", color="black", lw=2, label="serving DU (xApp)")
    ax[2].step(t, kpm, where="post", color="orange", lw=1.2, ls="--", label="DU reporting the UE (E2SM-KPM)")
    ax[2].set_yticks([1, 2], ["DU 1", "DU 2"])
    ax[2].set_ylim(0.5, 2.5)
    ax[2].set_xlabel("time in the pass (s)")
    ax[2].legend(loc="lower left", fontsize=9)
    for tt, oc in ho:
        for k in ax:
            k.axvline(tt, color="gray" if oc == "complete" else "red", ls=":", lw=1)
    n_ok = sum(1 for _, oc in ho if oc == "complete")
    fig.text(0.99, 0.005, f"{len(ho)} policy handovers, {n_ok} completed on the RAN (dotted lines)", ha="right",
             fontsize=9, color="gray")
    fig.tight_layout()
    fig.savefig(a.out, dpi=150)
    print("saved", a.out)


if __name__ == "__main__":
    main()
