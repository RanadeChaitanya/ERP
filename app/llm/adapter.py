"""The one thing the service asks of a model: given context and tools, propose tool calls or ask a short question."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


class ModelUnavailable(Exception):
    """Down, timed out, refused to serve us or not configured. The message is for logs, never for the person."""


@dataclass(frozen=True)
class ToolCall:
    name: str
    args: dict[str, Any]


@dataclass(frozen=True)
class ModelReply:
    calls: list[ToolCall] = field(default_factory=list)
    text: str = ""
    model: str = ""
    tokens_in: int = 0
    tokens_out: int = 0
    refused: bool = False


class ModelAdapter(Protocol):
    model: str

    def complete(self, system: str, tools: list[dict], messages: list[dict]) -> ModelReply:
        """`tools` is the registry's export (OpenAI function shape). Raises ModelUnavailable."""
        ...
