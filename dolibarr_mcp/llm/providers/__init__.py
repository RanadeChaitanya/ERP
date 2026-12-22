"""Picks the model client used by the evaluation (scripts/eval_mcp.py): any OpenAI-compatible endpoint (DeepSeek, OpenRouter, a local server).
The MCP server itself calls no model: the person's AI app is the model."""

from __future__ import annotations

from ...config import Settings
from ..adapter import ModelAdapter


def build_adapter(s: Settings) -> ModelAdapter:
    if s.llm_provider in ("local", "deepseek", "openrouter"):
        from .local import OpenAICompatibleAdapter

        return OpenAICompatibleAdapter(s)
    raise ValueError(f"unknown LLM_PROVIDER {s.llm_provider!r}")
