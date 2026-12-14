#!/usr/bin/env bash
# Regenerate every number and figure from the cached TLE file. Expected runtime on a 24-thread CPU: ~3-4 h.
set -euo pipefail
cd "$(dirname "$0")/.."
PY=".venv/bin/python"; export PYTHONPATH=src
$PY -c "from leoho.geometry import build_cache; import json; print(json.dumps(build_cache(), indent=1))"
$PY -m pytest -q tests
bash scripts/train_all.sh
$PY -m leoho.evaluate
$PY -m leoho.summarize
$PY -m leoho.plots
