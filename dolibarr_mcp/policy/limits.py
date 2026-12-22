"""How much one person may change, and how fast. Counted in memory per user (rate) and per session (totals)."""

from __future__ import annotations

import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Usage:
    last_minute: int = 0
    session_writes: int = 0
    session_r2_value: float = 0.0
    r2_locked: bool = False


class Limits:
    def __init__(self, lock_seconds: int, clock: Callable[[], float] = time.monotonic):
        self._lock_seconds, self._clock = lock_seconds, clock
        self._recent: dict[str, deque[float]] = defaultdict(deque)
        self._writes: dict[str, int] = defaultdict(int)
        self._value: dict[str, float] = defaultdict(float)
        self._locked: dict[str, float] = {}
        self._mutex = threading.Lock()

    def usage(self, user_id: str, session_id: str) -> Usage:
        now = self._clock()
        with self._mutex:
            recent = self._recent[user_id]
            while recent and now - recent[0] > 60:
                recent.popleft()
            return Usage(len(recent), self._writes[session_id], self._value[session_id], self._locked.get(user_id, 0) > now)

    def wrote(self, user_id: str, session_id: str, r2_value: float = 0.0) -> None:
        with self._mutex:
            self._recent[user_id].append(self._clock())
            self._writes[session_id] += 1
            self._value[session_id] += r2_value

    def lock_sensitive(self, user_id: str) -> None:
        """After too many wrong codes. Per user, so signing in again does not lift it."""
        with self._mutex:
            self._locked[user_id] = self._clock() + self._lock_seconds
