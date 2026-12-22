"""Undo takes back only what this service made, only for its owner, and only in time."""

from datetime import UTC, datetime, timedelta

import pytest

from dolibarr_mcp.registry.map.classify import DELETABLE, blocked_reason
from dolibarr_mcp.undo.handler import UNDOABLE, UndoHandler, UndoRefused
from dolibarr_mcp.undo.ledger import Ledger

NOW = datetime(2026, 12, 16, 12, 0, tzinfo=UTC)


class FakeClient:
    def __init__(self, records):
        self.records, self.deleted = records, []

    def get(self, path, **kw):
        return self.records.get(path)

    def request(self, method, path, json=None):
        assert method == "DELETE"
        self.deleted.append(path)
        self.records.pop(path, None)


def setup(records, window=10, now=NOW):
    ledger, client = Ledger(), FakeClient(records)
    return ledger, client, UndoHandler(ledger, lambda user: client, clock=lambda: now, window_minutes=window)


def test_deletes_a_draft_we_created_for_the_same_user_inside_the_window():
    l, c, h = setup({"/orders/7": {"id": "7", "statut": "0"}})
    e = l.add("order", 7, "asha", "create_draft_order", "k1", NOW - timedelta(minutes=3))
    assert "Undid" in h.undo("asha", e)
    assert c.deleted == ["/orders/7"] and l.get(e).undone_at


def test_refuses_a_record_we_did_not_create():
    l, c, h = setup({"/orders/99": {"id": "99", "statut": "0"}})
    with pytest.raises(UndoRefused) as x:
        h.undo("asha", 99)  # no ledger entry 99
    assert x.value.code == "not_in_ledger" and c.deleted == []


def test_refuses_a_record_created_by_another_user():
    l, c, h = setup({"/orders/7": {"statut": "0"}})
    e = l.add("order", 7, "ravi", "create_draft_order", "k2", NOW)
    with pytest.raises(UndoRefused) as x:
        h.undo("asha", e)
    assert x.value.code == "other_user" and c.deleted == []


@pytest.mark.parametrize("status", [1, 2, 3, -1])
def test_refuses_a_record_that_is_no_longer_a_draft(status):
    l, c, h = setup({"/orders/7": {"statut": str(status)}})
    e = l.add("order", 7, "asha", "create_draft_order", "k3", NOW)
    with pytest.raises(UndoRefused) as x:
        h.undo("asha", e)
    assert x.value.code == "not_draft" and c.deleted == []


def test_refuses_outside_the_time_window():
    l, c, h = setup({"/orders/7": {"statut": "0"}})
    e = l.add("order", 7, "asha", "create_draft_order", "k4", NOW - timedelta(minutes=11))
    with pytest.raises(UndoRefused) as x:
        h.undo("asha", e)
    assert x.value.code == "expired" and c.deleted == []


@pytest.mark.parametrize("supplied", ["7", "/orders/7", "7; DROP TABLE", 7.0, None, True, -1, "../users/1"])
def test_refuses_any_model_supplied_id(supplied):
    l, c, h = setup({"/orders/7": {"statut": "0"}, "/users/1": {}})
    l.add("order", 7, "asha", "create_draft_order", "k5", NOW)
    with pytest.raises(UndoRefused) as x:
        h.undo("asha", supplied)
    assert x.value.code == "not_in_ledger" and c.deleted == []


def test_refuses_to_undo_twice_and_unsupported_types():
    l, c, h = setup({"/orders/7": {"statut": "0"}})
    e = l.add("order", 7, "asha", "create_draft_order", "k6", NOW)
    h.undo("asha", e)
    with pytest.raises(UndoRefused) as x:
        h.undo("asha", e)
    assert x.value.code == "already_undone"
    e2 = l.add("payment", 5, "asha", "record_payment", "k7", NOW)
    with pytest.raises(UndoRefused) as y:
        h.undo("asha", e2)
    assert y.value.code == "unsupported_type"


def test_idempotency_key_cannot_be_ledgered_twice():
    import sqlite3

    l = Ledger()
    l.add("order", 1, "a", "t", "same")
    with pytest.raises(sqlite3.IntegrityError):
        l.add("order", 2, "a", "t", "same")


def test_the_handler_is_not_in_the_registry_and_is_never_exported_to_the_model():
    from datetime import date

    from dolibarr_mcp.registry.assemble import User, assemble
    from dolibarr_mcp.registry.export import model_tools
    from dolibarr_mcp.registry.registry import load_registry

    reg = load_registry()
    names = {t.name for t in reg.list()}
    assert not any("undo" in n for n in names) and {n for n in names if "delete" in n} <= {"delete_record"}
    for role in ("sales", "admin", "accountant", "warehouse"):
        a = assemble("undo that", User("A", role), today=date(2026, 12, 16), reg=reg, include_planned=True)
        assert not any("undo" in n for n in a.tool_names) and {n for n in a.tool_names if "delete" in n} <= {"delete_record"}
        assert "UndoHandler" not in a.render().decode()
    assert not any(("undo" in x["function"]["name"]) for x in model_tools(reg, include_planned=True))


def test_every_undoable_delete_exists_in_the_spec_and_is_blocked_for_the_model():
    import json

    from dolibarr_mcp.registry.map.generate import SPEC

    ops = {f"{m.upper()} {p}" for p, v in json.loads(SPEC.read_text(encoding="utf-8"))["paths"].items() for m in v}
    for rtype, (path, _) in UNDOABLE.items():
        tmpl = path.replace("{id}", "{id}")
        assert f"DELETE {tmpl}" in ops, (rtype, tmpl)
        assert tmpl in DELETABLE or blocked_reason("DELETE", tmpl)


def test_live_undo_removes_a_draft_order_we_created(test_client):
    cust = test_client.get("/thirdparties", mode=1, limit=1, properties="id")[0]["id"]
    oid = test_client.request("POST", "/orders", {"socid": cust, "date": "2026-12-16T10:00:00", "lines": []})
    l = Ledger()
    h = UndoHandler(l, lambda u: test_client, window_minutes=10)
    e = l.add("order", oid, "admin", "create_draft_order", f"live-{oid}")
    assert test_client.get(f"/orders/{oid}") is not None
    h.undo("admin", e)
    assert test_client.get(f"/orders/{oid}") is None
