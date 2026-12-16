"""Short memory per session: the last few turns and an unanswered question. Expires on its own; in memory only.

Only what was said and a one-line note of what was run is kept, with emails and phone numbers removed. Never results.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field

from ..observability.logs import redact
from ..registry.assemble import Turn


@dataclass
class Memory:
    turns: list[Turn] = field(default_factory=list)
    choices: list[str] = field(default_factory=list)  # numbered choices of the unanswered question
    touched: float = 0.0


class Conversations:
    def __init__(self, ttl_seconds: int, window_turns: int, clock: Callable[[], float] = time.monotonic):
        self._ttl, self._window, self._clock = ttl_seconds, window_turns, clock
        self._items: dict[str, Memory] = {}
        self._lock = threading.Lock()

    def get(self, session_id: str) -> Memory:
        now = self._clock()
        with self._lock:
            for sid in [k for k, v in self._items.items() if now - v.touched > self._ttl]:
                del self._items[sid]
            memory = self._items.get(session_id)
            return Memory(list(memory.turns), list(memory.choices)) if memory else Memory()

    def add(self, session_id: str, said: str, outcome: str, choices: list[str] | None = None) -> None:
        with self._lock:
            memory = self._items.setdefault(session_id, Memory())
            turns = [*memory.turns, Turn("user", str(redact(said[:300]))), Turn("assistant", str(redact(outcome[:300])))]
            memory.turns = turns[-2 * self._window :] if self._window else []
            memory.choices, memory.touched = list(choices or []), self._clock()

    def forget(self, session_id: str) -> None:
        with self._lock:
            self._items.pop(session_id, None)
