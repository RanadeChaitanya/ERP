"""Numbers from the audit trail: how much the assistant is used, how fast it answers, how often a person is asked,
says no, or a change fails. Read-only; it works on the trail of the voice panel and of the MCP server alike."""

from __future__ import annotations

import json
import sqlite3
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path


def percentile(values: list[int], share: float) -> int:
    """Nearest-rank percentile: share 0.95 of the values are at or below the answer."""
    ordered = sorted(values)
    return ordered[max(0, -(-len(ordered) * int(share * 100) // 100) - 1)] if ordered else 0


def summarise(path: Path | str, hours: int = 24) -> dict:
    since = (datetime.now(UTC) - timedelta(hours=hours)).isoformat(timespec="milliseconds")
    db = sqlite3.connect(f"file:{Path(path).as_posix()}?mode=ro", uri=True)
    n: Counter = Counter()
    times: dict[str, list[int]] = defaultdict(list)
    try:
        for kind, detail in db.execute("SELECT kind, detail FROM events WHERE at >= ?", (since,)):
            data = json.loads(detail)
            if kind == "call":
                times[data["tool"]].append(data["ms"])
            elif kind == "yes":
                n["confirmed"] += 1
            elif kind == "no":
                n["timed_out" if data.get("answer") == "timeout" else "declined"] += 1
            elif kind == "auto_yes":
                n["not_asked_small" if data.get("why") == "small request" else "covered_by_earlier_confirm"] += 1
            elif kind == "written":
                n["changes_ok" if data.get("ok") else "changes_unknown" if data.get("unknown") else "changes_failed"] += 1
            elif kind == "tool" and str(data.get("outcome", "")).startswith(("blocked", "refused", "invalid")):
                n["refused_or_invalid"] += 1
            elif kind == "undo":
                n["undo"] += 1
    finally:
        db.close()
    tools = {t: {"calls": len(v), "p50_ms": percentile(v, 0.5), "p95_ms": percentile(v, 0.95)} for t, v in sorted(times.items())}
    asked = n["confirmed"] + n["declined"] + n["timed_out"]
    changes = n["changes_ok"] + n["changes_failed"] + n["changes_unknown"]
    every = [ms for v in times.values() for ms in v]
    return {
        "hours": hours, "tool_calls": len(every), "p50_ms": percentile(every, 0.5), "p95_ms": percentile(every, 0.95),
        "changes": changes, "change_success_rate": round(n["changes_ok"] / changes, 3) if changes else None,
        "confirm_pages": asked, "decline_rate": round((n["declined"] + n["timed_out"]) / asked, 3) if asked else None,
        **{k: n[k] for k in ("confirmed", "declined", "timed_out", "not_asked_small", "covered_by_earlier_confirm", "refused_or_invalid", "undo")},
        "tools": tools,
    }
