"""Cost estimate from configured prices (USD per million tokens)."""

from __future__ import annotations


def estimate_usd(tokens_in: int, tokens_out: int, price_in: float, price_out: float) -> float:
    return round((tokens_in * price_in + tokens_out * price_out) / 1_000_000, 6)
