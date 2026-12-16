"""Token counting. Exact when the provider's own tokenizer is reachable; otherwise an estimate that says so."""
from __future__ import annotations

import os
import warnings
from dataclasses import dataclass

from .. import config


@dataclass(frozen=True)
class TokenCount:
    tokens: int
    method: str   # anthropic_api | tiktoken | estimate
    exact: bool


_warned = False


def count_tokens(text: str, provider: str | None = None) -> TokenCount:
    global _warned
    provider = (provider or config.LLM_PROVIDER).lower()
    if provider == "anthropic" and os.environ.get("ANTHROPIC_API_KEY"):
        import anthropic  # real count from the provider that will serve the model
        r = anthropic.Anthropic().messages.count_tokens(model=config.LLM_MODEL, messages=[{"role": "user", "content": text}])
        return TokenCount(r.input_tokens, "anthropic_api", True)
    if provider == "openai":
        try:
            import tiktoken
            return TokenCount(len(tiktoken.get_encoding("cl100k_base").encode(text)), "tiktoken", True)
        except ImportError:
            pass
    if not _warned:
        warnings.warn(f"No exact tokenizer for provider {provider!r} (no API key or library): token counts are ESTIMATES (chars/3.6).", stacklevel=2)
        _warned = True
    return TokenCount(round(len(text) / 3.6), "estimate", False)
