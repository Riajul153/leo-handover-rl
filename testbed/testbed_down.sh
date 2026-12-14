#!/usr/bin/env bash
# Stop everything (the RAN processes run as root, so use NIST stop.sh, not only the systemd unit).
T=~/oran/nist/OpenAirInterface_Testbed
systemctl --user stop leo-rcho leo-testbed 2>/dev/null || true
cd "$T" && ./stop.sh > ~/oran/logs/stop.log 2>&1
n=$(ps -eo comm | grep -c -E "^nr-softmodem|^nr-uesoftmode|^nearRT-RIC")
[ "$n" -eq 0 ] && echo "testbed stopped" || echo "WARNING: $n RAN/RIC processes still running"
