"""Who is this? Behind an interface so single sign-on can replace the password check later.

Dolibarr's POST /login (verified in api/class/api_login.class.php) checks the password and answers with the user's OWN
API key; it needs API_ENABLE_LOGIN_API and, if the user has no key yet, the right user.self.creer. The password is
passed through once and never stored or logged.
"""

from __future__ import annotations

import logging
import threading
import time
from collections import defaultdict, deque
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

from ..dolibarr import mappers
from ..dolibarr.client import DolibarrClient, DolibarrError

log = logging.getLogger("auth")


class AuthFailed(Exception):
    """One message for every cause, so a caller cannot probe which logins exist."""


@dataclass(frozen=True)
class Principal:
    identity: mappers.Identity
    api_key: str = field(repr=False)


class Authenticator(Protocol):
    def authenticate(self, username: str, password: str) -> Principal: ...


def identity_for(client: DolibarrClient) -> mappers.Identity:
    """The user a key belongs to, with rights and groups. Everything else in the answer is dropped here."""
    data = client.get("/users/info", includepermissions=1)
    if not data:
        raise AuthFailed("no user for this key")
    return mappers.identity(data)


class DolibarrPasswordAuthenticator:
    def __init__(self, make_client: Callable[[str | None], DolibarrClient]):
        self._client = make_client

    def authenticate(self, username: str, password: str) -> Principal:
        try:
            answer = self._client(None).request("POST", "/login", {"login": username, "password": password})
            key = answer["success"]["token"]
            return Principal(identity_for(self._client(key)), key)
        except DolibarrError as e:
            if e.status in (400, 401, 403, 404):
                raise AuthFailed("login refused by Dolibarr") from e
            raise
        except (KeyError, TypeError) as e:
            raise AuthFailed("unexpected login answer") from e


class LoginGuard:
    """Per-address rate limit and per-username lockout. In memory: restarting the service clears it."""

    def __init__(self, max_failures: int, lockout_seconds: int, per_minute: int, clock: Callable[[], float] = time.monotonic):
        self._max, self._lockout, self._per_minute, self._clock = max_failures, lockout_seconds, per_minute, clock
        self._failures: dict[str, int] = defaultdict(int)
        self._locked_until: dict[str, float] = {}
        self._attempts: dict[str, deque[float]] = defaultdict(deque)
        self._lock = threading.Lock()

    def check(self, username: str, address: str) -> str | None:
        """None if the attempt may proceed, else 'rate_limited' or 'locked'. Counts the attempt."""
        now = self._clock()
        with self._lock:
            recent = self._attempts[address]
            while recent and now - recent[0] > 60:
                recent.popleft()
            if len(recent) >= self._per_minute:
                return "rate_limited"
            recent.append(now)
            until = self._locked_until.get(username.lower())
            if until is not None:
                if now < until:
                    return "locked"
                del self._locked_until[username.lower()]
        return None

    def failed(self, username: str) -> None:
        name = username.lower()
        with self._lock:
            self._failures[name] += 1
            if self._failures[name] >= self._max:
                self._locked_until[name] = self._clock() + self._lockout
                self._failures[name] = 0
                log.warning("account locked after repeated failures", extra={"fields": {"username": name}})

    def succeeded(self, username: str) -> None:
        with self._lock:
            self._failures.pop(username.lower(), None)
