"""Load the single YAML config (every parameter lives in configs/default.yaml)."""
from __future__ import annotations

import copy
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
RESULTS = Path(__import__("os").environ.get("LEOHO_RESULTS", ROOT / "results"))   # redirect all outputs


def load_config(path: str | Path | None = None, **overrides) -> dict:
    import os
    path = path or os.environ.get("LEOHO_CONFIG")
    p = Path(path) if path else ROOT / "configs" / "default.yaml"
    if not p.is_absolute():
        p = ROOT / p
    cfg = yaml.safe_load(p.read_text())
    for k, v in overrides.items():          # dotted overrides, e.g. **{"load.enabled": False}
        d = cfg
        *head, last = k.split(".")
        for h in head:
            d = d[h]
        d[last] = v
    return cfg


def with_overrides(cfg: dict, **overrides) -> dict:
    c = copy.deepcopy(cfg)
    for k, v in overrides.items():
        d = c
        *head, last = k.split(".")
        for h in head:
            d = d[h]
        d[last] = v
    return c
