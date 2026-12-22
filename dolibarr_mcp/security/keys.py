"""Each user's DOLAPIKEY, encrypted at rest. Plain text exists only in memory while a call is made."""

from __future__ import annotations

import sqlite3
import threading
from datetime import UTC, datetime
from pathlib import Path

from .crypto import Vault


class KeyStore:
    def __init__(self, path: Path | str, vault: Vault):
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._lock = threading.Lock()
        self._vault = vault
        with self._lock, self._db:
            self._db.execute("CREATE TABLE IF NOT EXISTS user_keys(user_id TEXT PRIMARY KEY, blob BLOB NOT NULL, updated_at TEXT NOT NULL)")

    def put(self, user_id: str, api_key: str) -> None:
        with self._lock, self._db:
            self._db.execute("INSERT OR REPLACE INTO user_keys VALUES(?,?,?)", (user_id, self._vault.seal(api_key), datetime.now(UTC).isoformat()))

    def blob(self, user_id: str) -> bytes | None:
        with self._lock:
            row = self._db.execute("SELECT blob FROM user_keys WHERE user_id=?", (user_id,)).fetchone()
        return row[0] if row else None

    def get(self, user_id: str) -> str | None:
        blob = self.blob(user_id)
        return None if blob is None else self._vault.open(blob)

    def delete(self, user_id: str) -> None:
        with self._lock, self._db:
            self._db.execute("DELETE FROM user_keys WHERE user_id=?", (user_id,))

    def rotate(self) -> int:
        """Re-encrypt every row under the primary secret. Reads keep working throughout (old + new are both accepted)."""
        with self._lock, self._db:
            rows = self._db.execute("SELECT user_id, blob FROM user_keys").fetchall()
            for user_id, blob in rows:
                self._db.execute("UPDATE user_keys SET blob=? WHERE user_id=?", (self._vault.reseal(blob), user_id))
        return len(rows)
