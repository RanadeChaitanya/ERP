from types import SimpleNamespace as NS

import anthropic
import httpx
import httpx2
import pytest
from pydantic import SecretStr

from app.llm.adapter import ModelUnavailable
from app.llm.providers.anthropic_provider import AnthropicAdapter
from app.llm.providers.local import LocalAdapter

TOOLS = [{"type": "function", "function": {"name": "t", "description": "d", "parameters": {"type": "object", "properties": {}}}}]


def fake_sdk(create):
    return NS(beta=NS(messages=NS(create=create)))


def test_anthropic_request_shape_and_reply(settings):
    seen = {}

    def create(**kw):
        seen.update(kw)
        usage = NS(input_tokens=5, output_tokens=2, cache_read_input_tokens=None, cache_creation_input_tokens=None)
        return NS(stop_reason="tool_use", model=kw["model"], content=[NS(type="tool_use", name="t", input={"a": 1})], usage=usage)

    reply = AnthropicAdapter(settings, fake_sdk(create)).complete("sys", TOOLS, [{"role": "user", "content": "x"}])
    assert reply.calls[0].args == {"a": 1} and reply.tokens_in == 5
    assert "temperature" not in seen and "tool_choice" not in seen and seen["tools"][0]["input_schema"]


def test_anthropic_errors_and_a_missing_key_mean_unavailable(settings):
    def create(**kw):
        raise anthropic.APITimeoutError(request=httpx2.Request("POST", "http://x"))

    with pytest.raises(ModelUnavailable):
        AnthropicAdapter(settings, fake_sdk(create)).complete("s", TOOLS, [])
    with pytest.raises(ModelUnavailable):
        AnthropicAdapter(settings.model_copy(update={"anthropic_api_key": SecretStr("")})).complete("s", TOOLS, [])


def test_local_provider_speaks_the_openai_shape(settings):
    answer = {"choices": [{"message": {"tool_calls": [{"function": {"name": "t", "arguments": '{"a": 1}'}}]}}], "usage": {"prompt_tokens": 3}}
    ok = LocalAdapter(settings, httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(200, json=answer))))
    assert ok.complete("s", TOOLS, []).calls[0].args == {"a": 1}
    bad = LocalAdapter(settings, httpx.Client(transport=httpx.MockTransport(lambda r: httpx.Response(500))))
    with pytest.raises(ModelUnavailable):
        bad.complete("s", TOOLS, [])
    assert settings.llm_provider == "anthropic"  # the local model is off by default
