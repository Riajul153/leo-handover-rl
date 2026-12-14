#!/usr/bin/env bash
# Start the O-RAN testbed: Open5GS core, FlexRIC, OAI CU + DU1 + DU2, OAI nrUE (RF simulator), KPM monitor xApp.
# Uses NIST O-RAN-Testbed-Automation (two-DU handover scenario) and runs it as a background user service.
set -euo pipefail
T=~/oran/nist/OpenAirInterface_Testbed
cd "$T"
ST=$(./is_running.sh 2>/dev/null || true)
if grep -q "gNodeB: RUNNING" <<< "$ST"; then echo "testbed already running"; exit 0; fi
systemctl --user reset-failed leo-testbed 2>/dev/null || true
systemd-run --user --unit=leo-testbed --working-directory="$T" bash -c "./run_handover_scenario_bg.sh > $HOME/oran/logs/ho_scenario.log 2>&1"
echo -n "starting (about 1-2 min)"
for i in $(seq 1 120); do
  grep -q "Successfully started all components" ~/oran/logs/ho_scenario.log 2>/dev/null && { echo " up"; ./is_running.sh | grep -E "^(User|gNodeB|FlexRIC|xApp)"; exit 0; }
  grep -q -E "ERROR|did not|STOPPING" ~/oran/logs/ho_scenario.log 2>/dev/null && { echo " FAILED, see ~/oran/logs/ho_scenario.log"; exit 1; }
  sleep 2; echo -n "."
done
echo " timeout"; exit 1
