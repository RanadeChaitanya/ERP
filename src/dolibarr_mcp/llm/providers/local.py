"""Any OpenAI-compatible /chat/completions: DeepSeek's hosted API, or a model on our own hardware (data residency).

DeepSeek (api-docs.deepseek.com, read 2026-12-16): Bearer key, thinking is on by default and then needs every earlier
`reasoning_content` passed back when tools are sent, so it is switched off; that also makes `temperature` count.
"""

from __future__ import annotations

import json
import logging
import time

import httpx

from ...config import Settings
from ..adapter import ModelReply, ModelUnavailable, ToolCall

log = logging.getLogger(__name__)
DEEPSEEK_URL = "https://api.deepseek.com"
OPENROUTER_URL = "https://openrouter.ai/api/v1"


class OpenAICompatibleAdapter:
    def __init__(self, s: Settings, http: httpx.Client | None = None):
        self.model, self._temperature, self._max_tokens = s.llm_model, s.llm_temperature, s.llm_max_output_tokens
        base, self._headers, self._extra = str(s.llm_local_base_url), {}, {}
        if s.llm_provider in ("deepseek", "openrouter"):
            key = s.llm_api_key.get_secret_value() if s.llm_api_key else ""
            base = DEEPSEEK_URL if s.llm_provider == "deepseek" else OPENROUTER_URL  # OpenRouter: same request shape, other models
            self._extra = {"thinking": {"type": "disabled"}} if s.llm_provider == "deepseek" else {"reasoning": {"enabled": False}}  # as for DeepSeek itself: no hidden thinking
            self._headers = {"Authorization": f"Bearer {key}"} if key else None  # None: no key, so never call
        self._url = base.rstrip("/") + "/chat/completions"
        self._http = http or httpx.Client(timeout=s.llm_timeout_seconds, transport=httpx.HTTPTransport(retries=s.llm_max_retries))

    def complete(self, system: str, tools: list[dict], messages: list[dict]) -> ModelReply:
        if self._headers is None:
            raise ModelUnavailable("LLM_API_KEY is not set")
        body = {
            **self._extra,
            "model": self.model,
            "temperature": self._temperature,
            "max_tokens": self._max_tokens,
            **({"tools": tools} if tools else {}),
            "messages": [{"role": "system", "content": system}, *messages],
        }
        try:
            r = self._http.post(self._url, json=body, headers=self._headers)
            for _ in range(4):  # OpenRouter holds credit for requests still settling and says so: wait for them, then ask again
                if r.status_code != 402 or "in-flight" not in r.text:
                    break
                time.sleep(3)
                r = self._http.post(self._url, json=body, headers=self._headers)
            r.raise_for_status()
            data = r.json()
            message = data["choices"][0]["message"]
            calls = [ToolCall(c["function"]["name"], json.loads(c["function"]["arguments"] or "{}")) for c in message.get("tool_calls") or []]
        except (httpx.HTTPError, KeyError, IndexError, ValueError) as e:
            status = e.response.status_code if isinstance(e, httpx.HTTPStatusError) else ""
            log.warning("model call failed: %s %s %s", type(e).__name__, status, getattr(getattr(e, "response", None), "text", "")[:200])
            raise ModelUnavailable(f"{type(e).__name__} {status}".strip()) from e
        used = data.get("usage") or {}
        return ModelReply(
            calls=calls, text=(message.get("content") or "").strip(), model=self.model, tokens_in=used.get("prompt_tokens", 0), tokens_out=used.get("completion_tokens", 0)
        )
