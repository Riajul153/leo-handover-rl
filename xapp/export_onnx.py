"""Export a trained MaskablePPO actor to ONNX: obs (B, D) -> logits (B, K+1). The mask is applied by the xApp."""
import argparse
import sys
from pathlib import Path

import numpy as np
import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from sb3_contrib import MaskablePPO  # noqa: E402


class Actor(torch.nn.Module):
    def __init__(self, policy):
        super().__init__()
        self.p = policy

    def forward(self, obs):
        feats = self.p.extract_features(obs, self.p.pi_features_extractor)
        latent = self.p.mlp_extractor.forward_actor(feats)
        return self.p.action_net(latent)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--out", default="xapp/policy.onnx")
    a = ap.parse_args()
    model = MaskablePPO.load(a.model, device="cpu")
    actor = Actor(model.policy).eval()
    d = model.observation_space.shape[0]
    x = torch.randn(4, d)
    torch.onnx.export(actor, x, a.out, input_names=["obs"], output_names=["logits"],
                      dynamic_axes={"obs": {0: "batch"}, "logits": {0: "batch"}}, opset_version=17, dynamo=False)
    import onnxruntime as ort
    sess = ort.InferenceSession(a.out)
    xs = np.random.default_rng(0).standard_normal((256, d)).astype(np.float32)
    lo = sess.run(None, {"obs": xs})[0]
    with torch.no_grad():
        lt = actor(torch.as_tensor(xs)).numpy()
    print(f"exported {a.out}: obs dim {d}, actions {lo.shape[1]}, max |onnx - torch| = {np.abs(lo - lt).max():.2e}")


if __name__ == "__main__":
    main()
