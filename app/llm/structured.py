"""Checks a proposed call against the tool's own argument schema. The model is never trusted to have followed it."""

from __future__ import annotations

from jsonschema import Draft202012Validator

from .adapter import ToolCall


def schema_error(call: ToolCall, tools: list[dict]) -> str | None:
    """None if valid, else a short description the model can act on."""
    schema = next((t["function"]["parameters"] for t in tools if t["function"]["name"] == call.name), None)
    if schema is None:
        return f"there is no tool called {call.name!r}"
    problems = sorted(Draft202012Validator(schema).iter_errors(call.args), key=lambda e: list(map(str, e.path)))
    if not problems:
        return None
    return "; ".join(f"{'.'.join(map(str, e.path)) or 'arguments'}: {e.message}" for e in problems[:3])
