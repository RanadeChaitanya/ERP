"""The audit trail: who asked for what, what was decided and what changed. Append-only by database triggers, and each
entry carries the hash of the one before, so an edited or removed entry shows up in verify().
shortcut: entries cut off the END are not detectable from the file alone; ship the newest hash elsewhere (it is logged) if that matters."""

from __future__ import annotations

import hashlib
import json
import logging
import sqlite3
import threading
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path

from ..observability.logs import redact
from ..observability.tracing import trace_id

log = logging.getLogger("audit")
GENESIS = "0" * 64
FIELDS = ("seq", "at", "trace_id", "user_id", "login", "kind", "detail", "prev", "hash")
SCHEMA = """
CREATE TABLE IF NOT EXISTS events(seq INTEGER PRIMARY KEY, at TEXT NOT NULL, trace_id TEXT NOT NULL, user_id TEXT NOT NULL,
  login TEXT NOT NULL, kind TEXT NOT NULL, detail TEXT NOT NULL, prev TEXT NOT NULL, hash TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS events_no_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT, 'audit is append-only'); END;
CREATE TRIGGER IF NOT EXISTS events_no_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT, 'audit is append-only'); END;
"""


def _digest(row: tuple) -> str:
    return hashlib.sha256(json.dumps(row, ensure_ascii=False).encode()).hexdigest()


class AuditLog:
    def __init__(self, path: str | Path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(str(path), check_same_thread=False, isolation_level=None)
        self.db.executescript(SCHEMA)
        self._lock = threading.Lock()

    def append(self, kind: str, user_id: str, login: str, **detail) -> None:
        """Raises if it cannot be written: the caller of a change must not go on without it."""
        text = json.dumps(redact(detail), ensure_ascii=False, sort_keys=True, default=str)
        with self._lock:
            self.db.execute("BEGIN IMMEDIATE")  # two processes must not take the same place in the chain
            try:
                last = self.db.execute("SELECT seq, hash FROM events ORDER BY seq DESC LIMIT 1").fetchone()
                seq, prev = (last[0] + 1, last[1]) if last else (1, GENESIS)
                row = (seq, datetime.now(UTC).isoformat(timespec="milliseconds"), trace_id.get(), user_id, login, kind, text, prev)
                self.db.execute("INSERT INTO events VALUES(?,?,?,?,?,?,?,?,?)", (*row, _digest(row)))
                self.db.execute("COMMIT")
            except BaseException:
                self.db.execute("ROLLBACK")
                raise

    def verify(self) -> int | None:
        """None if the chain is whole, otherwise the number of the first entry that does not fit."""
        prev, expected = GENESIS, 1
        for row in self.db.execute("SELECT * FROM events ORDER BY seq"):
            if row[0] != expected or row[7] != prev or row[8] != _digest(row[:8]):
                return expected
            prev, expected = row[8], expected + 1
        return None

    def recent(self, limit: int = 100) -> list[dict]:
        rows = self.db.execute("SELECT * FROM events ORDER BY seq DESC LIMIT ?", (limit,)).fetchall()
        return [{**dict(zip(FIELDS, r, strict=True)), "detail": json.loads(r[6])} for r in rows]

    def sequences(self, limit: int = 30) -> list[dict]:
        """The newest requests, each with what was said and the tools the model asked for in order, with what became of each."""
        out: dict[str, dict] = {}
        rows = self.db.execute("SELECT trace_id, kind, detail, login, at FROM events WHERE kind IN ('request','tool') ORDER BY seq DESC LIMIT ?", (limit * 8,))
        for trace, kind, detail, login, at in reversed(rows.fetchall()):
            data = json.loads(detail)
            item = out.setdefault(trace, {"trace_id": trace, "at": at, "login": login, "said": "", "steps": []})
            if kind == "request":
                item["said"] = data.get("said", "")
            else:
                item["steps"].append({"tool": data.get("tool"), "outcome": data.get("outcome")})
        return list(out.values())[-limit:][::-1]

    def report(self, hours: int = 24, limit: int = 100) -> dict:
        """What the viewer shows: chain state, counts for the period, things to look at, and the newest entries."""
        since = (datetime.now(UTC) - timedelta(hours=hours)).isoformat(timespec="milliseconds")
        counts: Counter = Counter()
        alerts: list[str] = []
        for kind, detail, at, login in self.db.execute("SELECT kind, detail, at, login FROM events WHERE at >= ? ORDER BY seq", (since,)):
            data = json.loads(detail)
            counts[kind] += 1
            if kind == "answer" and data.get("result") == "blocked":
                counts["blocked"] += 1
                alerts.append(f"{at[:19]} {login}: refused: {data.get('screen', '')[:120]}")
            if kind == "tool" and str(data.get("outcome", "")).startswith(("invalid", "refused", "error")):
                counts["odd tool steps"] += 1
                alerts.append(f"{at[:19]} {login}: {data.get('tool')} {data.get('outcome')}")
            if kind == "written" and not data.get("ok"):
                counts["failed writes"] += 1
                alerts.append(f"{at[:19]} {login}: {data.get('tool')} failed or unconfirmed")
        broken = self.verify()
        if broken is not None:
            alerts.insert(0, f"THE AUDIT CHAIN IS BROKEN at entry {broken}. Treat the log as tampered with.")
        return {"chain_ok": broken is None, "hours": hours, "counts": dict(counts), "alerts": alerts[-20:], "sequences": self.sequences(), "events": self.recent(limit)}
