"""Check that the xApp's decisions equal the offline simulator's decisions on the same pass."""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from sb3_contrib import MaskablePPO  # noqa: E402

from leoho.config import load_config, with_overrides  # noqa: E402
from leoho.env import site_data  # noqa: E402
from leoho.scenario import build_episode  # noqa: E402
from leoho.train import batch_rollout, dr_scale_for, ppo_act  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--trace", default="xapp/trace")
    ap.add_argument("--config", default=None)
    a = ap.parse_args()
    meta = json.load(open(f"{a.trace}/meta.json"))
    cfg = with_overrides(load_config(a.config), **{"load.enabled": meta["load"] == "on"})
    ep = build_episode(cfg, site_data(cfg, meta["site"]), meta["start_s"], meta["seed"])
    sim = batch_rollout(cfg, [ep], ppo_act(MaskablePPO.load(a.model, device="cpu")), dr_scale=dr_scale_for(cfg))[0]
    dec = [json.loads(x) for x in open(f"{a.trace}/decisions.jsonl")]
    xs = [d["serving_cell"] if d["action"] == "stay" else d["target_cell"] for d in dec]
    same = sum(int(p == q) for p, q in zip(xs, sim.log["serving"]))
    print(f"serving cell agrees on {same}/{len(xs)} seconds; handovers xApp {sum(d['action'] == 'handover' for d in dec)}"
          f" vs simulator {sum(sim.log['ho'])}")
    sys.exit(0 if same == len(xs) else 1)


if __name__ == "__main__":
    main()
