"""Claude through the official SDK, with native tool use.

No `temperature` is sent: current Claude models answer 400 to a non-default value. No forced tool choice either (also a
400); the system prompt steers. The SDK retries only transient failures (connection, 408/409/429, 5xx).
"""

from __future__ import annotations

from typing import Any

import anthropic

from ...config import Settings
from ..adapter import ModelReply, ModelUnavailable, ToolCall


class AnthropicAdapter:
    def __init__(self, s: Settings, client: Any = None):
        self.model = s.llm_model
        self._max_tokens, self._effort = s.llm_max_output_tokens, s.llm_effort
        key = s.anthropic_api_key.get_secret_value() if s.anthropic_api_key else ""
        if client is None and key:
            client = anthropic.Anthropic(api_key=key, timeout=s.llm_timeout_seconds, max_retries=s.llm_max_retries)
        self._client = client  # None: the service runs, and says the assistant is unavailable

    def complete(self, system: str, tools: list[dict], messages: list[dict]) -> ModelReply:
        if self._client is None:
            raise ModelUnavailable("ANTHROPIC_API_KEY is not set")
        native = [{"name": f["name"], "description": f["description"], "input_schema": f["parameters"]} for f in (t["function"] for t in tools)]
        request: dict[str, Any] = {"model": self.model, "max_tokens": self._max_tokens, "system": system, "messages": messages, **({"tools": native} if native else {})}
        if not self.model.startswith("claude-haiku-4-5"):  # that one rejects `effort`
            request["output_config"] = {"effort": self._effort}
        if self.model == "claude-sonnet-5-5":  # a safety decline is re-run on Anthropic's chosen fallback model
            request |= {"betas": ["server-side-fallback-2026-07-01"], "fallbacks": "default"}
            create = self._client.beta.messages.create
        else:
            create = self._client.messages.create
        try:
            r = create(**request)
        except anthropic.APIError as e:
            raise ModelUnavailable(f"{type(e).__name__} {getattr(e, 'status_code', '')}".strip()) from e
        used = r.usage
        cached = (getattr(used, "cache_read_input_tokens", 0) or 0) + (getattr(used, "cache_creation_input_tokens", 0) or 0)
        return ModelReply(
            calls=[ToolCall(b.name, dict(b.input)) for b in r.content if b.type == "tool_use"] if r.stop_reason != "refusal" else [],
            text=" ".join(b.text for b in r.content if b.type == "text").strip(),
            model=r.model,
            tokens_in=used.input_tokens + cached,
            tokens_out=used.output_tokens,
            refused=r.stop_reason == "refusal",
        )
