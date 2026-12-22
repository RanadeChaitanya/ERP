"""The code a sensitive action needs, so it cannot be confirmed by reflex."""

from __future__ import annotations

import hmac
import secrets


def new_code() -> str:
    return f"{secrets.randbelow(900) + 100}"


def matches(expected: str, given: str | None) -> bool:
    typed = "".join(ch for ch in given or "" if ch.isdigit())
    return hmac.compare_digest(typed.encode(), expected.encode())
