"""One trace id per request, carried in a context variable so every log line can include it without passing it around."""

from __future__ import annotations

import uuid
from contextvars import ContextVar

trace_id: ContextVar[str] = ContextVar("trace_id", default="-")


def new_trace_id() -> str:
    value = uuid.uuid4().hex
    trace_id.set(value)
    return value
