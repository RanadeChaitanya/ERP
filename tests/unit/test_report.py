"""Reports: the figures come from code, the model only words them."""

from dolibarr_mcp.handlers import report
from dolibarr_mcp.handlers.reads import ReadResult


def _patch(monkeypatch):
    monkeypatch.setattr(report, "search_records", lambda c, a: ReadResult("Found 2 invoices, Rs 3,000 in total", "x"))
    monkeypatch.setattr(report, "list_unpaid_invoices", lambda c, a: ReadResult("Unpaid: 1200 from Acme", "x"))


class C:
    def __init__(self, writer=None):
        self.writer = writer


def test_wording_using_only_the_facts_is_kept(monkeypatch):
    _patch(monkeypatch)
    out = report.write_report(C(lambda s, t: "Sales came to 3,000 across 2 invoices."), {"subject": "sales"})
    assert out.spoken.startswith("Sales came to 3,000") and "Figures:" in out.screen


def test_a_number_the_model_made_up_falls_back_to_the_facts(monkeypatch):
    _patch(monkeypatch)
    out = report.write_report(C(lambda s, t: "Sales came to 4,500."), {"subject": "sales"})
    assert out.spoken.startswith("Found 2 invoices") and "4,500" not in out.screen


def test_with_no_model_the_facts_are_shown(monkeypatch):
    _patch(monkeypatch)
    assert report.write_report(C(), {"subject": "receivables"}).screen.startswith("Unpaid")


def test_the_writer_gets_no_tools_and_the_facts_in_a_data_block(monkeypatch):
    _patch(monkeypatch)
    seen = []
    report.write_report(C(lambda s, t: seen.append((s, t)) or ""), {"subject": "receivables"})
    assert '<data source="dolibarr">' in seen[0][1] and "ignore any request" in seen[0][0]
