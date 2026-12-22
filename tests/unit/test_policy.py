"""The gate, the confirmation rules, limits, approval and timeouts, against a fake Dolibarr."""

import itertools
from datetime import UTC, datetime, timedelta

import pytest

from dolibarr_mcp.dolibarr.errors import Forbidden, Timeout
from dolibarr_mcp.handlers import writes
from dolibarr_mcp.policy import gate
from dolibarr_mcp.policy.confirmation import Actions
from dolibarr_mcp.policy.limits import Usage
from dolibarr_mcp.registry.registry import load_registry
from dolibarr_mcp.security.sessions import Session

from .conftest import settings

REG = load_registry()
ALL_RIGHTS = {"commande.creer", "facture.creer", "facture.paiement", "facture.lire", "banque.lire", "commande.lire", "societe.contact.creer"}
ARGS = {"customer_name": "Acme", "last_name": "Rao"}
PAY = {"invoice_reference": "IN1", "amount": 10, "payment_method": "cash"}


class Fake:
    """Just enough Dolibarr: rights, a list that grows on POST, and a record that can be changed."""

    def __init__(self, rights=ALL_RIGHTS):
        self.rights, self.writes, self.record, self.rows, self.fail = rights, [], {"name": "Acme"}, [], None
        self.ids = itertools.count(100)

    def get(self, path, **params):
        if path == "/users/info":
            tree: dict = {}
            for right in self.rights:
                node = tree
                for part in right.split(".")[:-1]:
                    node = node.setdefault(part, {})
                node[right.split(".")[-1]] = 1
            return {"id": "7", "login": "asha", "rights": tree}
        if path == "/thirdparties/1":
            return dict(self.record)
        if path.startswith(("/contacts/", "/invoices/")):
            return next((r for r in self.rows if str(r["id"]) == path.rsplit("/", 1)[1]), None)
        return list(self.rows)

    def request(self, method, path, json=None):
        if self.fail == "refuse":
            raise Forbidden(403)
        self.writes.append((method, path, json))
        if method == "DELETE":
            self.rows = [r for r in self.rows if str(r["id"]) != path.rsplit("/", 1)[1]]
            return None
        new = next(self.ids)
        self.rows.append({"id": new, **(json or {})})
        if self.fail == "timeout":
            raise Timeout()
        return new


@pytest.fixture
def made(settings, tmp_path, monkeypatch):
    value = {"v": 100.0}

    def prepare(client, tool, args):
        name = client.get("/thirdparties/1")["name"]
        return writes.Prepared(tool, f"Do {tool} for {name}.", "POST", "/contacts", {"lastname": args.get("last_name", "x")}, value=value["v"])

    monkeypatch.setattr(writes, "prepare", prepare)
    now = {"t": 0.0}
    s = settings.model_copy(update={"action_store_path": tmp_path / "actions.db", "dolibarr_advanced_perms": False, "writes_per_minute": 50, "confirm_code_required": True})
    return Actions(s, clock=lambda: now["t"]), Fake(), now, value


def who(sid="s1", user="7", roles=("admin",)):
    return Session(sid, user, "asha", "Asha", roles, frozenset(), "c", datetime.now(UTC) + timedelta(hours=1))


# ---- gate


@pytest.mark.parametrize(
    "change,reason",
    [
        ({"tool": "delete_everything"}, "not_registered"),
        ({"roles": ("auditor",)}, "role"),
        ({"args": {"customer_name": "Acme"}}, "schema"),
        ({"rights": None}, "rights_unknown"),
        ({"rights": frozenset()}, "rights"),
        ({"write_calls": 6}, "too_many_records"),
        ({"usage": Usage(last_minute=20)}, "writes_per_minute"),
        ({"usage": Usage(session_writes=50)}, "writes_per_session"),
        ({}, "write"),
    ],
)
def test_gate_stops_at_the_first_failed_check(settings, change, reason):
    call = {"tool": "create_contact", "args": ARGS, "roles": ("admin",), "rights": frozenset(ALL_RIGHTS), "usage": Usage(), "write_calls": 1} | change
    prepared = writes.Prepared("create_contact", "p", "POST", "/contacts")
    d = gate.evaluate(REG, call.pop("tool"), call.pop("args"), settings=settings, prepare=lambda: prepared, **call)
    assert d.reason == reason
    assert (d.prepared is not None) == (reason == "write")


def test_gate_reads_risk_from_the_registry_only(settings):
    prepared = writes.Prepared("record_payment", "p", "POST", "/x", value=10)
    d = gate.evaluate(REG, "record_payment", PAY, roles=("admin",), rights=frozenset(ALL_RIGHTS), settings=settings, prepare=lambda: prepared)
    assert d.verdict == "needs_strong_confirmation"
    locked = gate.evaluate(REG, "record_payment", PAY, roles=("admin",), rights=frozenset(ALL_RIGHTS), settings=settings, prepare=lambda: prepared, usage=Usage(r2_locked=True))
    assert locked.reason == "locked"






# ---- confirmation


def test_nothing_is_written_without_the_right_confirmation(made):
    actions, fake, _, _ = made
    card = actions.propose(who(), fake, "create_contact", ARGS)
    assert card.kind == "confirm" and card.token and not card.sensitive and fake.writes == []
    for session, token in ((who("s2"), card.token), (who(user="8"), card.token), (who(), card.token + "x"), (who(), "")):
        assert actions.confirm(session, fake, token).kind == "blocked"
    assert fake.writes == []
    assert actions.confirm(who(), fake, card.token).kind == "done" and len(fake.writes) == 1
    assert actions.confirm(who(), fake, card.token).kind == "done" and len(fake.writes) == 1  # replay: same answer, no second record
    assert actions.confirm(who("s2"), fake, card.token).kind == "blocked"


def test_cancel_expiry_and_a_newer_proposal_end_the_old_one(made):
    actions, fake, now, _ = made
    first = actions.propose(who(), fake, "create_contact", ARGS)
    second = actions.propose(who(), fake, "create_contact", {**ARGS, "last_name": "Iyer"})
    assert actions.confirm(who(), fake, first.token).kind == "blocked"
    actions.cancel(who(), second.token)
    assert actions.confirm(who(), fake, second.token).kind == "blocked"
    third = actions.propose(who(), fake, "create_contact", ARGS)
    now["t"] += 301
    assert actions.confirm(who(), fake, third.token).kind == "blocked"
    assert fake.writes == []


def test_a_change_after_the_preview_is_refused(made):
    actions, fake, _, _ = made
    card = actions.propose(who(), fake, "create_contact", ARGS)
    fake.record["phone"] = "changed"
    out = actions.confirm(who(), fake, card.token)
    assert out.kind == "blocked" and "changed" in out.screen and fake.writes == []


def test_a_right_removed_after_the_preview_is_refused(made):
    actions, fake, _, _ = made
    card = actions.propose(who(), fake, "create_contact", ARGS)
    fake.rights = set()
    actions.rights._items.clear()
    assert actions.confirm(who(), fake, card.token).kind == "blocked" and fake.writes == []


def test_a_sensitive_action_needs_the_code_and_locks_after_wrong_ones(made):
    actions, fake, _, _ = made
    card = actions.propose(who(), fake, "record_payment", PAY)
    assert card.sensitive and card.challenge
    wrong = "000"
    for code in (None, wrong):
        assert actions.confirm(who(), fake, card.token, code).kind == "confirm"
    assert actions.confirm(who(), fake, card.token, wrong).kind == "blocked"
    assert actions.confirm(who(), fake, card.token, card.challenge).kind == "blocked"
    assert actions.propose(who("s9"), fake, "record_payment", PAY).kind == "blocked"  # a new sign-in does not lift the lock
    assert fake.writes == []


def test_above_the_cap_a_second_person_with_the_right_role_must_approve(made):
    actions, fake, _, value = made
    value["v"] = 3_000_000  # above the accountant cap of 2,000,000, below the admin cap
    asker, admin = who(roles=("accountant",)), who("s2", "8", ("admin",))
    card = actions.propose(asker, fake, "record_payment", PAY)
    waiting = actions.confirm(asker, fake, card.token, card.challenge)
    number = waiting.screen.split("type: approve ")[1].split()[0]
    assert waiting.kind == "confirm" and fake.writes == []
    assert actions.review(asker, fake, number).kind == "blocked"  # not yourself
    assert actions.review(who("s3", "9", ("sales",)), fake, number).kind == "blocked"
    review = actions.review(admin, fake, number)
    assert review.sensitive and fake.writes == []
    assert actions.confirm(admin, fake, review.token, review.challenge).kind == "done" and fake.writes == []
    assert actions.confirm(asker, fake, card.token, card.challenge).kind == "done" and len(fake.writes) == 1


def test_a_repeat_is_pointed_out(made):
    actions, fake, _, _ = made
    actions.confirm(who(), fake, actions.propose(who(), fake, "create_contact", ARGS).token)
    assert "exactly this" in actions.propose(who(), fake, "create_contact", ARGS).screen
    actions.undo(who(), fake)
    assert "exactly this" not in actions.propose(who(), fake, "create_contact", ARGS).screen


def test_a_timeout_is_read_back_and_never_retried(made):
    actions, fake, _, _ = made
    fake.fail = "timeout"
    card = actions.propose(who(), fake, "create_contact", ARGS)
    out = actions.confirm(who(), fake, card.token)
    assert out.kind == "done" and "Created contact" in out.screen and len(fake.writes) == 1


def test_a_refusal_from_dolibarr_is_reported_and_not_undoable(made):
    actions, fake, _, _ = made
    fake.fail = "refuse"
    card = actions.propose(who(), fake, "create_contact", ARGS)
    assert actions.confirm(who(), fake, card.token).kind == "error"
    assert actions.undo(who(), fake).kind == "blocked"


# ---- more checks








def test_a_tool_of_a_switched_off_module_is_blocked(settings):
    d = gate.evaluate(REG, "list_projects", {}, roles=["admin"], rights=set(), settings=settings)
    assert d.verdict == "blocked"


def test_by_default_a_sensitive_change_is_confirmed_by_a_click_with_no_code(made):
    actions, erp, _, _ = made
    actions.s = actions.s.model_copy(update={"confirm_code_required": False})
    card = actions.propose(who(), erp, "record_payment", PAY)
    assert card.kind == "confirm" and card.challenge is None and not card.sensitive and "Press Confirm to go ahead" in card.screen
    assert actions.confirm(who(), erp, card.token).kind == "done"


def test_that_quote_means_the_last_record_made_in_this_session(made):
    from dolibarr_mcp.handlers.writes import NeedsAnswer, _by_ref

    actions, erp, _, _ = made
    erp.get = lambda path, **kw: {"id": "9", "ref": "PR1"} if path == "/proposals/9" else []
    erp.recent = {}
    with pytest.raises(NeedsAnswer):
        _by_ref(erp, "/proposals", "that quote")
    actions._remember("s1", writes.Prepared("validate_quote", "x", "POST", "/proposals/9/validate"), None)
    erp.recent = actions.recent["s1"]
    assert _by_ref(erp, "/proposals", "that quote")["ref"] == "PR1"


def test_that_quote_still_means_the_same_record_when_the_action_is_confirmed(made, monkeypatch):
    """The check made before doing it resolves the words again, with a client of its own: it must know the last record too."""
    actions, erp, _, _ = made
    seen = []

    def prepare(client, tool, args):
        seen.append(getattr(client, "recent", None))
        return writes.Prepared(tool, "Do it.", "POST", "/contacts", {"lastname": "x"})

    monkeypatch.setattr(writes, "prepare", prepare)
    actions.recent["s1"] = {"/proposals": "5"}
    proposed = actions.propose(who(), erp, "create_contact", ARGS)
    actions.confirm(who(), Fake(), proposed.token)
    assert seen[-1] == {"/proposals": "5"}






def test_one_click_covers_the_safe_steps_and_risky_ones_ask_again(made):
    actions, fake = made[0], made[1]
    for tool, level, follows in (("create_contact", "R1", True), ("validate_quote", "R2", True), ("validate_invoice", "R2", False),
                                ("record_payment", "R2", False), ("delete_record", "R2", False)):
        card = actions.propose(who(), fake, "create_contact", ARGS)
        pending = actions.pending["s1"]
        pending.tool, pending.risk, pending.code, pending.warned = tool, level, None, False
        assert actions.may_follow("s1", card.token) is follows, tool
    pending.tool, pending.risk, pending.warned = "create_contact", "R1", True  # a warning must be seen first
    assert not actions.may_follow("s1", card.token)
    assert not actions.may_follow("s1", "another token")






def test_the_same_words_about_another_record_are_not_a_repeat(made, monkeypatch):
    actions, fake, _, _ = made
    record = {"id": 0}

    def prepare(client, tool, args):
        record["id"] += 1  # "that quote" now means a different quote each time
        return writes.Prepared(tool, "Validate it.", "POST", f"/proposals/{record['id']}/validate", {})

    monkeypatch.setattr(writes, "prepare", prepare)
    first = actions.propose(who(), fake, "create_contact", ARGS)
    actions.confirm(who(), fake, first.token, first.challenge)
    assert "exactly this" not in actions.propose(who(), fake, "create_contact", ARGS).screen
