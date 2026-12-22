"""Usage numbers from the audit trail.  python scripts/metrics.py [--hours 24] [--db var/audit.db] [--json]"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from dolibarr_mcp.observability.metrics import summarise


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--hours", type=int, default=24)
    p.add_argument("--db", type=Path, default=ROOT / "var" / "audit.db")
    p.add_argument("--json", action="store_true")
    a = p.parse_args()
    if not a.db.exists():
        sys.exit(f"No audit trail at {a.db}")
    m = summarise(a.db, a.hours)
    if a.json:
        print(json.dumps(m, indent=2))
        return
    tools = m.pop("tools")
    for key, value in m.items():
        print(f"{key:28} {value}")
    for name, t in tools.items():
        print(f"  {name:28} calls {t['calls']:4}  p50 {t['p50_ms']:6} ms  p95 {t['p95_ms']:6} ms")


if __name__ == "__main__":
    main()
