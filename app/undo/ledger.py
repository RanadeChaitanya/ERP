"""Undo ledger: what OUR service created, for whom, and when. Append-only except for the 'undone_at' stamp. SQLite for demos."""
from __future__ import annotations

import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


@dataclass(frozen=True)
class Entry:
    entry_id: int
    record_type: str
    record_id: str
    user: str
    created_at: datetime
    tool: str
    idempotency_key: str
    undone_at: datetime | None
    restore: str | None = None  # JSON with what to put back, for changes that are not a new record


SCHEMA = """CREATE TABLE IF NOT EXISTS undo_ledger(
  entry_id INTEGER PRIMARY KEY AUTOINCREMENT, record_type TEXT NOT NULL, record_id TEXT NOT NULL, user TEXT NOT NULL,
  created_at TEXT NOT NULL, tool TEXT NOT NULL, idempotency_key TEXT NOT NULL UNIQUE, undone_at TEXT, restore TEXT)"""


class Ledger:
    def __init__(self, path: str | Path = ":memory:"):
        self.db = sqlite3.connect(str(path), check_same_thread=False)  # one writer: callers hold the action lock
        self.db.execute(SCHEMA)

    def add(self, record_type: str, record_id: str | int, user: str, tool: str, idempotency_key: str, created_at: datetime | None = None, restore: str | None = None) -> int:
        """Called by the write handler right after Dolibarr confirms the create. The same idempotency key cannot be added twice."""
        at = (created_at or datetime.now(timezone.utc)).isoformat()
        cur = self.db.execute("INSERT INTO undo_ledger(record_type,record_id,user,created_at,tool,idempotency_key,restore) VALUES(?,?,?,?,?,?,?)",
                              (record_type, str(record_id), user, at, tool, idempotency_key, restore))
        self.db.commit()
        return cur.lastrowid

    def get(self, entry_id: int) -> Entry | None:
        r = self.db.execute("SELECT * FROM undo_ledger WHERE entry_id=?", (entry_id,)).fetchone()
        return self._row(r) if r else None

    def last_for(self, user: str) -> Entry | None:
        r = self.db.execute("SELECT * FROM undo_ledger WHERE user=? AND undone_at IS NULL ORDER BY entry_id DESC LIMIT 1", (user,)).fetchone()
        return self._row(r) if r else None

    def mark_undone(self, entry_id: int, at: datetime) -> None:
        self.db.execute("UPDATE undo_ledger SET undone_at=? WHERE entry_id=? AND undone_at IS NULL", (at.isoformat(), entry_id))
        self.db.commit()

    @staticmethod
    def _row(r) -> Entry:
        return Entry(r[0], r[1], r[2], r[3], datetime.fromisoformat(r[4]), r[5], r[6], datetime.fromisoformat(r[7]) if r[7] else None, r[8])
