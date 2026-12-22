"""The model context stays within its token budget."""

import json
import warnings

from dolibarr_mcp import config
from dolibarr_mcp.registry.export import chains_text
from dolibarr_mcp.registry.map.generate import OUT
from dolibarr_mcp.registry.tokens import count_tokens


def _section_tokens():
    return {p.stem: count_tokens(p.read_text(encoding="utf-8")) for p in (OUT / "sections").glob("*.txt")}


def test_overview_plus_the_largest_likely_combination_fits_the_budget():
    """Largest likely = the PICKER_MAX_SECTIONS biggest sections loaded together, plus overview and chains."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        secs = _section_tokens()
        overview = count_tokens((OUT / "overview.txt").read_text(encoding="utf-8"))
        chains = count_tokens(chains_text())
    biggest = sorted((c.tokens for c in secs.values()), reverse=True)[: config.PICKER_MAX_SECTIONS]
    total = overview.tokens + chains.tokens + sum(biggest)
    print(f"index material {total} tokens vs budget {config.INDEX_BUDGET_TOKENS} ({overview.method}, {'exact' if overview.exact else 'ESTIMATE'})")
    assert total <= config.INDEX_BUDGET_TOKENS


def test_sizes_report_says_whether_it_is_exact():
    s = json.loads((OUT / "sizes.json").read_text())
    assert "exact" in s and s["method"] in ("anthropic_api", "tiktoken", "estimate")
    if not s["exact"]:
        assert "ESTIMATE" in s["note"]


def test_counter_marks_an_estimate_when_no_exact_tokenizer_is_available(monkeypatch):
    import dolibarr_mcp.registry.tokens as t

    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setattr(t, "_warned", False)
    import pytest

    with pytest.warns(UserWarning, match="ESTIMATES"):
        r = t.count_tokens("hello world there", provider="anthropic")
    assert r.exact is False and r.method == "estimate"
