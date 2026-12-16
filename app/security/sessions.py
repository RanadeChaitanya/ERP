"""Short-lived, signed, revocable sessions. The token is `id.signature`; the state stays on the server."""

from __future__ import annotations

import hashlib
import hmac
import secrets
import threading
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Protocol


@dataclass(frozen=True)
class Session:
    session_id: str
    user_id: str
    login: str
    display_name: str
    roles: tuple[str, ...]
    rights: frozenset[str]
    csrf: str
    expires_at: datetime


class SessionStore(Protocol):
    """What a Redis-backed store would have to implement."""

    def save(self, session: Session) -> None: ...
    def get(self, session_id: str) -> Session | None: ...
    def delete(self, session_id: str) -> None: ...


class MemorySessionStore:
    def __init__(self) -> None:
        self._items: dict[str, Session] = {}
        self._lock = threading.Lock()

    def save(self, session: Session) -> None:
        now = datetime.now(UTC)
        with self._lock:
            for sid in [k for k, v in self._items.items() if v.expires_at <= now]:
                del self._items[sid]
            self._items[session.session_id] = session

    def get(self, session_id: str) -> Session | None:
        with self._lock:
            return self._items.get(session_id)

    def delete(self, session_id: str) -> None:
        with self._lock:
            self._items.pop(session_id, None)


def _now() -> datetime:
    return datetime.now(UTC)


class SessionManager:
    def __init__(self, secret: str, ttl_minutes: int, store: SessionStore | None = None, clock: Callable[[], datetime] = _now):
        self._secret = secret.encode()
        self._ttl = timedelta(minutes=ttl_minutes)
        self._store = store or MemorySessionStore()
        self._clock = clock

    def _sign(self, session_id: str) -> str:
        return hmac.new(self._secret, session_id.encode(), hashlib.sha256).hexdigest()

    def create(self, *, user_id: str, login: str, display_name: str, roles: tuple[str, ...], rights: frozenset[str]) -> tuple[str, Session]:
        sid = secrets.token_urlsafe(24)
        session = Session(sid, user_id, login, display_name, roles, rights, secrets.token_urlsafe(24), self._clock() + self._ttl)
        self._store.save(session)
        return f"{sid}.{self._sign(sid)}", session

    def resolve(self, token: str | None) -> Session | None:
        sid, _, signature = (token or "").partition(".")
        if not sid or not hmac.compare_digest(signature.encode(), self._sign(sid).encode()):
            return None
        session = self._store.get(sid)
        if session is None or session.expires_at <= self._clock():
            return None
        return session

    def revoke(self, session: Session) -> None:
        self._store.delete(session.session_id)
