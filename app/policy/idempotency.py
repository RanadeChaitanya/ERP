"""What was already done. One key per confirmation: the same key returns the stored answer instead of writing again."""

from __future__ import annotations

import hashlib
import json
import sqlite3
from datetime import UTC, datetime, timedelta
from pathlib import Path


def key_for(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def args_hash(tool: str, args: dict) -> str:
    return hashlib.sha256(f"{tool}|{json.dumps(args, sort_keys=True, ensure_ascii=False).lower()}".encode()).hexdigest()


class Executed:
    """Lives in the same SQLite file as the undo ledger, so an undone action stops counting as a repeat."""

    def __init__(self, path: str | Path):
        self.db = sqlite3.connect(str(path), check_same_thread=False)  # callers hold the action lock
        self.db.execute(
            "CREATE TABLE IF NOT EXISTS executed(key TEXT PRIMARY KEY, user_id TEXT NOT NULL, session_id TEXT NOT NULL,"
            " args_hash TEXT NOT NULL, at TEXT NOT NULL, message TEXT NOT NULL, ledger_entry INTEGER)"
        )

    def add(self, key: str, user_id: str, session_id: str, what: str, message: str, ledger_entry: int | None = None) -> None:
        self.db.execute("INSERT INTO executed VALUES(?,?,?,?,?,?,?)", (key, user_id, session_id, what, datetime.now(UTC).isoformat(), message, ledger_entry))
        self.db.commit()

    def replay(self, key: str, user_id: str, session_id: str) -> str | None:
        row = self.db.execute("SELECT message FROM executed WHERE key=? AND user_id=? AND session_id=?", (key, user_id, session_id)).fetchone()
        return row[0] if row else None

    def minutes_since_same(self, user_id: str, what: str, window_minutes: int) -> int | None:
        """How long ago this user did exactly this, unless they have undone it since."""
        now = datetime.now(UTC)
        row = self.db.execute(
            "SELECT at, ledger_entry FROM executed WHERE user_id=? AND args_hash=? AND at>=? ORDER BY at DESC LIMIT 1",
            (user_id, what, (now - timedelta(minutes=window_minutes)).isoformat()),
        ).fetchone()
        if not row:
            return None
        if row[1] is not None:
            undone = self.db.execute("SELECT undone_at FROM undo_ledger WHERE entry_id=?", (row[1],)).fetchone()
            if undone and undone[0]:
                return None
        return int((now - datetime.fromisoformat(row[0])).total_seconds() // 60)
