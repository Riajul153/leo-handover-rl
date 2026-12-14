"""Inline results/explorer/data.json into the explorer page: results/explorer/starlink_handover_explorer.html."""
import os
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
res = Path(os.environ.get("LEOHO_RESULTS", root / "results"))
html = (root / "web" / "explorer_template.html").read_text()
data = (res / "explorer" / "data.json").read_text()
assert "</script" not in data
out = res / "explorer" / "starlink_handover_explorer.html"
out.write_text(html.replace("/*__DATA__*/", data))
print(out, out.stat().st_size // 1024, "KB")
sys.exit(0)
