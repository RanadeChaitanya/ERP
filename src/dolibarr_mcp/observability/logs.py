"""Structured JSON logging with redaction applied to every record, whoever wrote it."""

from __future__ import annotations

import json
import logging
import re
import sys
from datetime import UTC, datetime

from .tracing import trace_id

SECRET_NAMES = re.compile(r"(api_?key|dolapikey|password|passwd|secret|token|authorization|cookie|csrf)", re.IGNORECASE)
# name=value, name: value and "name": "value" forms inside free text such as an upstream error body
INLINE = re.compile(r"""((?:api_?key|dolapikey|password|passwd|secret|token|authorization)["']?\s*[:=]\s*["']?)([^\s"',&}]+)""", re.IGNORECASE)
EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
PHONE = re.compile(r"(?<![\w.])\+?\d[\d -]{8,}\d(?![\w.])")


def redact(value: object) -> object:
    if isinstance(value, dict):
        return {k: "***" if SECRET_NAMES.search(str(k)) else redact(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [redact(v) for v in value]
    if isinstance(value, str):
        return PHONE.sub("<phone>", EMAIL.sub("<email>", INLINE.sub(r"\1***", value)))
    return value


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        out = {
            "ts": datetime.now(UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "trace_id": trace_id.get(),
            "msg": redact(record.getMessage()),
        }
        fields = getattr(record, "fields", None)
        if fields:
            out["fields"] = redact(fields)
        if record.exc_info:
            out["error"] = redact(self.formatException(record.exc_info))
        return json.dumps(out, default=str)


def setup_logging(level: str, stream=None) -> None:
    handler = logging.StreamHandler(stream or sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(level)
    for noisy in ("httpx", "httpcore"):  # they log full URLs, including search terms with names in them
        logging.getLogger(noisy).setLevel("WARNING")
