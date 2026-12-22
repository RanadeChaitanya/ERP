"""The usage numbers must match what was written to the audit trail."""

from dolibarr_mcp.audit.store import AuditLog
from dolibarr_mcp.observability.metrics import percentile, summarise


def test_percentile_is_nearest_rank():
    assert percentile([], 0.95) == 0 and percentile([5], 0.5) == 5 and percentile(list(range(1, 101)), 0.95) == 95


def test_summarise_counts_the_trail(tmp_path):
    log = AuditLog(tmp_path / "a.db")
    for kind, detail in [("call", {"tool": "check_stock", "ms": 10}), ("call", {"tool": "check_stock", "ms": 30}), ("yes", {}), ("no", {"answer": "timeout"}),
                         ("auto_yes", {"why": "small request"}), ("written", {"ok": True}), ("written", {"ok": False}), ("tool", {"outcome": "blocked"})]:
        log.append(kind, "7", "asha", **detail)
    m = summarise(tmp_path / "a.db")
    assert (m["tool_calls"], m["confirm_pages"], m["not_asked_small"], m["change_success_rate"], m["decline_rate"], m["refused_or_invalid"]) == (2, 2, 1, 0.5, 0.5, 1)
    assert m["tools"]["check_stock"] == {"calls": 2, "p50_ms": 10, "p95_ms": 30}
