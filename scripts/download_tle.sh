#!/usr/bin/env bash
# Download the Starlink GP set ONCE (CelesTrak asks users not to poll; it refuses repeats within 2 h).
set -euo pipefail
cd "$(dirname "$0")/.."
f=data/raw/starlink_$(date -u +%Y%m%d).tle
[ -s "$f" ] && { echo "exists: $f"; exit 0; }
curl -sf --max-time 300 -o "$f" "https://celestrak.org/NORAD/elements/gp.php?GROUP=starlink&FORMAT=tle"
n=$(( $(wc -l < "$f") / 3 )); echo "$f: $n satellites"
[ "$n" -gt 1000 ] || { echo "download looks wrong:"; head -3 "$f"; rm -f "$f"; exit 1; }
