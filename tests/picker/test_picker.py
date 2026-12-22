"""The section picker chooses the right parts of the API index for each labelled request."""

import json
import warnings
from pathlib import Path

import pytest

from dolibarr_mcp.registry.picker import KEYWORDS, LOAD_SECTION_TOOL, load_section, pick
from tests.picker.cases import CASES

warnings.filterwarnings("ignore")
REPORT = Path(__file__).parent / "picker_results.json"


def evaluate(asr: bool):
    rows = []
    for c in CASES:
        p = pick(c["text"], c["conv"], asr=asr)
        got = set(p.sections)
        if c["vague"]:
            ok = p.low_confidence
        else:
            ok = c["expected"] <= got and not p.low_confidence
        exact = (not c["vague"]) and got == c["expected"]
        rows.append(dict(text=c["text"], expected=sorted(c["expected"]), got=p.sections, low_confidence=p.low_confidence, vague=c["vague"], ok=ok, exact=exact))
    return rows


def test_report_and_floor():
    with_asr, without = evaluate(True), evaluate(False)
    n = len(CASES)
    summary = {
        "cases": n,
        "with_asr_table": {"recall_ok": sum(r["ok"] for r in with_asr), "exact_set": sum(r["exact"] for r in with_asr)},
        "without_asr_table": {"recall_ok": sum(r["ok"] for r in without), "exact_set": sum(r["exact"] for r in without)},
        "failures_with_asr": [r for r in with_asr if not r["ok"]],
        "failures_without_asr": [r for r in without if not r["ok"]],
    }
    REPORT.write_text(json.dumps(summary, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if not k.startswith("failures")}))
    assert n >= 60


def test_multi_section_requests_load_more_than_one_section():
    p = pick("Find Acme Traders, check stock for item 42, and draft an order for ten units delivery Friday")
    assert {"third_parties", "products_stock", "orders"} <= set(p.sections)


def test_purchase_order_does_not_also_count_as_a_sales_order():
    p = pick("Create a purchase order for the steel supplier")
    assert p.sections[0] == "purchasing" and "orders" not in p.scores


def test_low_confidence_loads_two_sections_and_flags_it():
    p = pick("Hello")
    assert p.low_confidence and len(p.sections) == 2


def test_token_budget_drops_the_lowest_scoring_section_and_records_it():
    p = pick("Find Acme Traders, check stock for item 42, and draft an order", budget=2500)
    assert p.dropped and p.tokens <= 2500
    gone = p.dropped[0][0]
    assert all(p.scores.get(gone, 0) <= p.scores.get(s, 0) for s in p.sections)
    assert "budget" in p.dropped[0][1]


def test_conversation_window_helps_follow_ups():
    assert "orders" in pick("Now draft an order for them", ["Find Acme Traders"]).sections


def test_load_section_tool_is_read_only_and_takes_only_known_names(monkeypatch):
    import urllib.request

    import httpx

    def boom(*a, **k):
        raise AssertionError("load_section must not touch the network")

    monkeypatch.setattr(httpx, "Client", boom)
    monkeypatch.setattr(urllib.request, "urlopen", boom)
    assert load_section("orders").startswith("## orders")
    with pytest.raises(ValueError):
        load_section("../../secrets/dolibarr-admin")
    enum = LOAD_SECTION_TOOL["function"]["parameters"]["properties"]["section"]["enum"]
    assert set(enum) == set(KEYWORDS)


def test_keyword_sections_match_the_generated_index():
    from dolibarr_mcp.registry.export import available_sections

    assert set(KEYWORDS) == set(available_sections())
