#!/usr/bin/env bash
# Live loop demo: KPM-like indications over UDP -> policy xApp (ONNX) -> RC-style decision log.
# PERIOD=1.0 runs in real time (10 min); default 0.02 s per indication (12 s).
set -euo pipefail
cd "$(dirname "$0")/.."
PY=.venv/bin/python; PORT=${PORT:-36421}; PERIOD=${PERIOD:-0.02}; TRACE=${TRACE:-xapp/trace}; ONNX=${ONNX:-xapp/policy.onnx}
DR=$($PY -c "import sys,json; sys.path.insert(0,'src'); from leoho.config import load_config; from leoho.geometry import cache_dir; print(json.load(open(cache_dir(load_config())/'doppler_rate_p99.json'))['p99'])")
$PY xapp/policy_xapp.py --onnx "$ONNX" --trace "$TRACE" --udp $PORT --dr "$DR" --out "$TRACE/decisions_udp.jsonl" &
XP=$!; sleep 1
$PY xapp/send_kpm.py --trace "$TRACE" --port $PORT --period "$PERIOD"
wait $XP
cmp <(cut -d, -f1-4 "$TRACE/decisions.jsonl") <(cut -d, -f1-4 "$TRACE/decisions_udp.jsonl") && echo "UDP loop decisions identical to file replay"
