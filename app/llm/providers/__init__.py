"""Picks which model provider to use from the settings (Anthropic, an OpenAI-compatible one, or a fake for tests)."""

from __future__ import annotations

from ...config import Settings
from ..adapter import ModelAdapter


def build_adapter(s: Settings) -> ModelAdapter:
    if s.llm_provider in ("local", "deepseek", "openrouter"):
        from .local import OpenAICompatibleAdapter

        return OpenAICompatibleAdapter(s)
    if s.llm_provider == "anthropic":
        from .anthropic_provider import AnthropicAdapter

        return AnthropicAdapter(s)
    raise ValueError(f"unknown LLM_PROVIDER {s.llm_provider!r}")
