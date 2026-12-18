"""Propose, confirm and undo against the throwaway instance (port 8081, database dolibarr_test)."""

from contextlib import closing
from datetime import UTC, datetime, timedelta

import pytest
from cryptography.fernet import Fernet

from app.config import Settings
from app.dolibarr.client import DolibarrClient
from app.dolibarr.errors import DolibarrError
from app.handlers.writes import commit, prepare
from app.policy.confirmation import Actions
from app.security.sessions import Session

from ..integration.test_live_auth import URL, passwords  # noqa: F401
from .common import delete_order

LINES = [{"product": "MIS-ABR-002", "quantity": 2}]


@pytest.fixture
def live(tmp_path, test_client):
    s = Settings(
        _env_file=None,
        key_encryption_secret=Fernet.generate_key().decode(),
        session_secret="s" * 48,
        dolibarr_base_url=test_client.base_url,
        action_store_path=tmp_path / "actions.db",
        audit_database_url=f"sqlite:///{tmp_path / 'audit.db'}",
        dolibarr_advanced_perms=False,
        writes_per_minute=100,
        confirm_code_required=True,  # the typed-code mechanism is still tested; off by default
    )
    me = test_client.get("/users/info")
    session = Session("live", str(me["id"]), me["login"], "Tester", ("admin",), frozenset(), "c", datetime.now(UTC) + timedelta(hours=1))
    return Actions(s), test_client, session


def run(live, tool, args):
    actions, c, session = live
    card = actions.propose(session, c, tool, args)
    assert card.kind == "confirm", card.screen
    out = actions.confirm(session, c, card.token, card.challenge)
    assert out.kind == "done", out.screen
    entry = actions.ledger.last_for(session.user_id)
    return card, out, entry.record_id


def count(c, path):
    rows = c.get(path, sortfield="t.rowid", sortorder="DESC", limit=1)
    return int(rows[0]["id"]) if rows else 0


def test_draft_order_matches_the_preview_and_undo_removes_it(live, data):
    actions, c, session = live
    before = count(c, "/orders")
    card = actions.propose(session, c, "create_draft_order", {"customer_name": data["customer"], "lines": LINES})
    assert card.kind == "confirm" and count(c, "/orders") == before, "a proposal must not write"
    out = actions.confirm(session, c, card.token)
    oid = actions.ledger.last_for(session.user_id).record_id
    order = c.get(f"/orders/{oid}")
    assert order["ref"] in out.screen and data["customer"] in card.screen
    assert [float(x["qty"]) for x in order["lines"]] == [2.0]
    assert f"at {float(order['lines'][0]['subprice']):,.2f}" in card.screen
    assert f"Total with tax {float(order['total_ttc']):,.2f}" in card.screen
    newest = count(c, "/orders")
    assert actions.confirm(session, c, card.token).screen == out.screen and count(c, "/orders") == newest
    assert actions.undo(session, c).kind == "done" and c.get(f"/orders/{oid}") is None


@pytest.mark.parametrize(
    "tool,args,path",
    [
        ("create_draft_quote", lambda d: {"customer_name": d["customer"], "lines": LINES}, "/proposals"),
        ("create_contact", lambda d: {"customer_name": d["customer"], "last_name": "Gatecheck", "phone": "9800000002"}, "/contacts"),
        ("create_agenda_event", lambda d: {"title": "Gate check visit", "start": "2027-03-03 11:00"}, "/agendaevents"),
    ],
)
def test_each_create_can_be_undone(live, data, tool, args, path):
    actions, c, session = live
    _, _, rid = run(live, tool, args(data))
    assert c.get(f"{path}/{rid}")
    assert actions.undo(session, c).kind == "done"
    assert c.get(f"{path}/{rid}") is None


def test_order_from_quote_and_note_can_be_undone(live, data):
    actions, c, session = live
    _, _, qid = run(live, "create_draft_quote", {"customer_name": data["customer"], "lines": LINES})
    ref = c.get(f"/proposals/{qid}")["ref"]
    run(live, "add_note_to_record", {"record_type": "quote", "record_reference": ref, "note_text": "call back Monday"})
    assert c.get(f"/proposals/{qid}")["note_private"] == "call back Monday"
    assert actions.undo(session, c).kind == "done" and not c.get(f"/proposals/{qid}")["note_private"]
    c.request("POST", f"/proposals/{qid}/validate", {"notrigger": 0})
    c.request("POST", f"/proposals/{qid}/close", {"status": 2, "notrigger": 0})
    ref = c.get(f"/proposals/{qid}")["ref"]
    _, _, oid = run(live, "create_order_from_quote", {"quote_reference": ref})
    assert actions.undo(session, c).kind == "done" and c.get(f"/orders/{oid}") is None
    c.request("POST", f"/proposals/{qid}/settodraft", {})
    assert actions.undo(session, c).kind == "done" and c.get(f"/proposals/{qid}") is None


def test_a_record_changed_after_the_preview_is_refused(live, data):
    actions, c, session = live
    _, _, oid = run(live, "create_draft_order", {"customer_name": data["customer"], "lines": LINES})
    ref = c.get(f"/orders/{oid}")["ref"]
    card = actions.propose(session, c, "add_note_to_record", {"record_type": "order", "record_reference": ref, "note_text": "mine"})
    c.request("PUT", f"/orders/{oid}", {"note_private": "someone else"})
    out = actions.confirm(session, c, card.token)
    assert out.kind == "blocked" and c.get(f"/orders/{oid}")["note_private"] == "someone else"
    delete_order(c, oid)


def test_sensitive_actions_need_the_code_and_cannot_be_undone(live, data):
    actions, c, session = live
    _, _, oid = run(live, "create_draft_order", {"customer_name": data["customer"], "lines": LINES})
    ref = c.get(f"/orders/{oid}")["ref"]
    card = actions.propose(session, c, "validate_order", {"order_reference": ref})
    assert card.sensitive and actions.confirm(session, c, card.token).kind == "confirm"
    assert int(c.get(f"/orders/{oid}")["statut"]) == 0
    assert actions.confirm(session, c, card.token, card.challenge).kind == "done"
    assert int(c.get(f"/orders/{oid}")["statut"]) == 1
    refused = actions.undo(session, c)  # must not reach back to the order created before
    assert refused.kind == "blocked" and c.get(f"/orders/{oid}")
    delete_order(c, oid)


def test_dolibarr_still_refuses_if_the_gate_is_bypassed(passwords, data, test_client):  # noqa: F811
    with closing(DolibarrClient(None, base_url=URL)) as anon:
        key = anon.request("POST", "/login", {"login": "demo_norights", "password": passwords["demo_norights"]})["success"]["token"]
    prepared = prepare(test_client, "create_draft_order", {"customer_name": data["customer"], "lines": LINES})
    with pytest.raises(DolibarrError):
        commit(DolibarrClient(key, base_url=URL), prepared)
