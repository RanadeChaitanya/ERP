"""A model on our own hardware behind an OpenAI-compatible /chat/completions, for data-residency installs. Off by default."""

from __future__ import annotations

import json

import httpx

from ...config import Settings
from ..adapter import ModelReply, ModelUnavailable, ToolCall


class LocalAdapter:
    def __init__(self, s: Settings, http: httpx.Client | None = None):
        self.model, self._temperature, self._max_tokens = s.llm_model, s.llm_temperature, s.llm_max_output_tokens
        self._url = str(s.llm_local_base_url).rstrip("/") + "/chat/completions"
        self._http = http or httpx.Client(timeout=s.llm_timeout_seconds, transport=httpx.HTTPTransport(retries=s.llm_max_retries))

    def complete(self, system: str, tools: list[dict], messages: list[dict]) -> ModelReply:
        body = {
            "model": self.model,
            "temperature": self._temperature,
            "max_tokens": self._max_tokens,
            "tools": tools,
            "messages": [{"role": "system", "content": system}, *messages],
        }
        try:
            r = self._http.post(self._url, json=body)
            r.raise_for_status()
            data = r.json()
            message = data["choices"][0]["message"]
            calls = [ToolCall(c["function"]["name"], json.loads(c["function"]["arguments"] or "{}")) for c in message.get("tool_calls") or []]
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as e:
            raise ModelUnavailable(type(e).__name__) from e
        used = data.get("usage") or {}
        return ModelReply(
            calls=calls, text=(message.get("content") or "").strip(), model=self.model, tokens_in=used.get("prompt_tokens", 0), tokens_out=used.get("completion_tokens", 0)
        )
