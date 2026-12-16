"""Replays scripted replies for tests and records what it was asked."""

from __future__ import annotations

from ..adapter import ModelReply


class FakeAdapter:
    model = "fake-model"

    def __init__(self, *script: ModelReply | Exception):
        self.script = list(script)
        self.requests: list[dict] = []

    def complete(self, system: str, tools: list[dict], messages: list[dict]) -> ModelReply:
        self.requests.append({"system": system, "tools": tools, "messages": [dict(m) for m in messages]})
        if not self.script:
            return ModelReply(model=self.model)
        step = self.script.pop(0)
        if isinstance(step, Exception):
            raise step
        return step
