"""The user's real Dolibarr rights, read with the user's own key and cached briefly. Unknown means denied."""

from __future__ import annotations

import logging
import threading
import time
from collections.abc import Callable

from ..dolibarr.client import DolibarrClient, DolibarrError
from ..security.auth import identity_for

log = logging.getLogger("rights")


class RightsCache:
    def __init__(self, ttl_seconds: float = 30, clock: Callable[[], float] = time.monotonic):
        self._ttl, self._clock = ttl_seconds, clock
        self._items: dict[str, tuple[float, frozenset[str]]] = {}
        self._lock = threading.Lock()

    def get(self, user_id: str, client: DolibarrClient) -> frozenset[str] | None:
        with self._lock:
            hit = self._items.get(user_id)
        if hit and self._clock() - hit[0] < self._ttl:
            return hit[1]
        try:
            who = identity_for(client)
        except (DolibarrError, KeyError, ValueError) as e:
            log.warning("rights unreadable", extra={"fields": {"user_id": user_id, "problem": type(e).__name__}})
            return None
        with self._lock:
            self._items[user_id] = (self._clock(), who.rights)
        return who.rights
