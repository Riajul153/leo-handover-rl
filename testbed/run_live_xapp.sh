#!/usr/bin/env bash
# Run the RL policy as an xApp on the live testbed for one Starlink pass (600 s, real time):
#   pass replayed on the radio + handovers over E2SM-RC. Then draw the timeline figure.
# Options via env: CHANNEL=0 (no pass on the radio), HO_VIA=telnet (old path), PERIOD=0.5, STEPS=600
set -euo pipefail
cd "$(dirname "$0")/.."
T=~/oran/nist/OpenAirInterface_Testbed
R=$T/RAN_Intelligent_Controllers/Flexible-RIC
ST=$(cd "$T" && ./is_running.sh 2>/dev/null || true)
grep -q "gNodeB: RUNNING" <<< "$ST" || { echo "testbed not running: bash testbed/testbed_up.sh"; exit 1; }
if systemctl --user is-active --quiet leo-live; then
  echo "the always-on loop (leo-live) is already driving the testbed and the dashboard is live."
  echo "for a manual run: systemctl --user stop leo-live   (start it again afterwards)"; exit 1
fi
if [ "${HO_VIA:-rc}" = rc ] && ! systemctl --user is-active --quiet leo-rcho; then
  systemctl --user reset-failed leo-rcho 2>/dev/null || true
  systemd-run --user --unit=leo-rcho --working-directory="$R/flexric" bash -c \
    "./build/examples/xApp/c/leo_rc_ho/xapp_rc_ho -c ../configs/flexric.conf -p $R/flexric/build/flexric_libraries/lib/flexric/ > $HOME/oran/logs/xapp_rc_ho.log 2>&1" >/dev/null
  sleep 6; tail -2 ~/oran/logs/xapp_rc_ho.log
fi
DR=$(PYTHONPATH=src .venv/bin/python -c "import json; from leoho.config import load_config; from leoho.geometry import cache_dir; print(json.load(open(cache_dir(load_config()) / 'doppler_rate_p99.json'))['p99'])")
UE_IP=$($T/User_Equipment/install_scripts/get_ue_namespace_ip.sh ue 1)
mkdir -p results/testbed
CH=""; [ "${CHANNEL:-1}" = 1 ] && CH="--channel --ue_telnet $UE_IP:9095"
.venv/bin/python xapp/live_ran_xapp.py --onnx xapp/policy.onnx --trace xapp/trace --dr "$DR" \
  --period "${PERIOD:-1.0}" --steps "${STEPS:-600}" --ho_via "${HO_VIA:-rc}" $CH \
  --kpm_csv $R/logs/KPI_Metrics.csv --cu_log $T/Next_Generation_Node_B/logs/split_cu_stdout.txt \
  --ue_log $T/User_Equipment/logs/ue1_stdout.txt --out results/testbed/live_xapp_decisions.jsonl \
  | tee results/testbed/live_xapp_stdout.txt
.venv/bin/python xapp/plot_live_run.py
