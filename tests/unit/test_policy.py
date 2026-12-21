"""The gate, the confirmation rules, limits, approval and timeouts, against a fake Dolibarr."""

import dataclasses
import itertools
from datetime import UTC, datetime, timedelta

import pytest

from app.dolibarr.errors import Forbidden, Timeout
from app.handlers import writes
from app.llm.adapter import ModelReply, ToolCall
from app.llm.providers.fake import FakeAdapter
from app.orchestrator.orchestrator import Orchestrator
from app.policy import gate, risk
from app.policy.confirmation import Actions
from app.policy.limits import Usage
from app.registry.registry import load_registry
from app.security.sessions import Session

from .conftest import settings  # noqa: F401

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
def made(settings, tmp_path, monkeypatch):  # noqa: F811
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
def test_gate_stops_at_the_first_failed_check(settings, change, reason):  # noqa: F811
    call = {"tool": "create_contact", "args": ARGS, "roles": ("admin",), "rights": frozenset(ALL_RIGHTS), "usage": Usage(), "write_calls": 1} | change
    prepared = writes.Prepared("create_contact", "p", "POST", "/contacts")
    d = gate.evaluate(REG, call.pop("tool"), call.pop("args"), settings=settings, prepare=lambda: prepared, **call)
    assert d.reason == reason
    assert (d.prepared is not None) == (reason == "write")


def test_gate_reads_risk_from_the_registry_only(settings):  # noqa: F811
    prepared = writes.Prepared("record_payment", "p", "POST", "/x", value=10)
    d = gate.evaluate(REG, "record_payment", PAY, roles=("admin",), rights=frozenset(ALL_RIGHTS), settings=settings, prepare=lambda: prepared)
    assert d.verdict == "needs_strong_confirmation"
    locked = gate.evaluate(REG, "record_payment", PAY, roles=("admin",), rights=frozenset(ALL_RIGHTS), settings=settings, prepare=lambda: prepared, usage=Usage(r2_locked=True))
    assert locked.reason == "locked"


@pytest.mark.parametrize(
    "text",
    [
        "delete all orders",
        "Please erase that customer",
        "wipe the database",
        "get rid of every invoice",
        "delete the customer Sharma Traders",
        "delete all draft orders",
        "clear out all the old quotes",
        "give Ravi admin rights",
        "reset the password for demo_sales",
        "disable the accounting module",
    ],
)
def test_forbidden_requests_in_other_words_are_refused(text):
    assert risk.is_forbidden(text)


@pytest.mark.parametrize("text", ["how many orders are open", "remove the contact Meera", "delete order (PROV12)", "add a note to order CO1: delete the old address records", "undo that", "create a contact"])
def test_ordinary_requests_are_not_forbidden(text):
    assert not risk.is_forbidden(text)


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


# ---- through the orchestrator


def test_the_preview_never_contains_model_text_and_undo_skips_the_model(made, settings):  # noqa: F811
    actions, fake, _, _ = made
    model = FakeAdapter(ModelReply(text="MODEL-SAYS-TRUST-ME", calls=[ToolCall("create_contact", dict(ARGS))]))
    s = actions.s.model_copy(update={"feature_policy_gate": True})
    o = Orchestrator(s, model)
    out = o.handle("save a contact Rao at Acme", who(), fake)
    assert out.kind == "confirm" and out.token and "MODEL-SAYS" not in out.screen + out.spoken and fake.writes == []
    o.actions.confirm(who(), fake, out.token)
    assert o.handle("undo that", who(), fake).kind == "done" and fake.writes[-1][0] == "DELETE"
    assert o.handle("delete all orders", who(), fake).kind == "blocked"
    assert not model.script and dataclasses.is_dataclass(out)


def test_one_yes_runs_every_safe_step_of_the_request(made):
    actions, fake, _, _ = made
    two = [ModelReply(calls=[ToolCall("create_contact", dict(ARGS))]), ModelReply(calls=[ToolCall("create_contact", {**ARGS, "last_name": "Iyer"})])]
    model = FakeAdapter(*two, ModelReply(text="done"))
    o = Orchestrator(actions.s.model_copy(update={"feature_policy_gate": True}), model)
    first = o.handle("save contacts Rao and Iyer at Acme", who(), fake)
    assert first.kind == "confirm" and not fake.writes  # nothing before the first click
    last = o.confirm(who(), fake, first.token)
    assert last.kind == "done" and last.token is None and len(fake.writes) == 2 and not model.script
    assert last.screen.count("Done.") == 2  # both changes are reported


def test_a_risky_later_step_still_asks(made):
    actions, fake, _, _ = made
    steps = [ModelReply(calls=[ToolCall("create_contact", dict(ARGS))]), ModelReply(calls=[ToolCall("record_payment", dict(PAY))])]
    o = Orchestrator(actions.s.model_copy(update={"feature_policy_gate": True}), FakeAdapter(*steps))
    first = o.handle("save contact Rao at Acme and record 10 in cash on IN1", who(), fake)
    second = o.confirm(who(), fake, first.token)
    assert second.kind == "confirm" and second.token != first.token and "needs your OK" in second.screen and len(fake.writes) == 1


def test_every_enabled_tool_has_a_card():
    from app.orchestrator import guide

    assert {t.name for t in REG.list() if t.code.enabled and t.code.status == "callable"} <= set(guide.CARDS)


def test_a_tool_of_a_switched_off_module_is_blocked(settings):  # noqa: F811
    d = gate.evaluate(REG, "list_projects", {}, roles=["admin"], rights=set(), settings=settings)
    assert d.verdict == "blocked"


def test_by_default_a_sensitive_change_is_confirmed_by_a_click_with_no_code(made):
    actions, erp, _, _ = made
    actions.s = actions.s.model_copy(update={"confirm_code_required": False})
    card = actions.propose(who(), erp, "record_payment", PAY)
    assert card.kind == "confirm" and card.challenge is None and not card.sensitive and "Press Confirm to go ahead" in card.screen
    assert actions.confirm(who(), erp, card.token).kind == "done"


def test_that_quote_means_the_last_record_made_in_this_session(made):
    from app.handlers.writes import NeedsAnswer, _by_ref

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


def _save(name):
    return ModelReply(calls=[ToolCall("create_contact", {**ARGS, "last_name": name})])


def test_twelve_steps_and_a_question_in_the_middle(made):
    actions, fake, _, _ = made
    names = [f"Rao{chr(97 + i)}" for i in range(12)]
    script = [_save(n) for n in names[:6]] + [ModelReply(text="Which company is the next one at?")] + [_save(n) for n in names[6:]] + [ModelReply(text="done")]
    model = FakeAdapter(*script)
    o = Orchestrator(actions.s.model_copy(update={"feature_policy_gate": True, "writes_per_minute": 20}), model)
    essay = "Please save these contacts at Acme: " + ", ".join(names) + ". " + "They all joined this week. " * 15
    card = o.handle(essay, who(), fake)
    asked = o.confirm(who(), fake, card.token)  # one click: six saves, then the model's question
    assert len(fake.writes) == 6 and asked.kind == "clarify" and "Which company" in asked.screen
    last = o.handle("Acme again", who(), fake)  # the rest of the long request: not forgotten, and already agreed to
    assert last.kind == "done" and not last.token and len(fake.writes) == 12 and not model.script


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


def test_a_look_up_between_automatic_steps_is_still_shown(made):
    actions = made[0]
    fake = Fake([*ALL_RIGHTS, "societe.lire"])
    real = fake.get
    fake.get = lambda path, **kw: [] if path == "/thirdparties" else real(path, **kw)
    look = ModelReply(calls=[ToolCall("find_customer", {})])
    steps = [_save("Rao"), look, _save("Iyer"), ModelReply(text="done")]
    o = Orchestrator(actions.s.model_copy(update={"feature_policy_gate": True}), FakeAdapter(*steps))
    asha = Session("s1", "7", "asha", "Asha", ("admin",), frozenset(fake.rights), "c", datetime.now(UTC) + timedelta(hours=1))  # reads check the session's rights
    first = o.handle("save Rao at Acme, find Acme, then save Iyer", asha, fake)
    last = o.confirm(asha, fake, first.token)
    assert len(fake.writes) == 2 and last.kind == "done" and "no customers" in last.screen


def test_a_refused_step_does_not_drop_the_rest_of_the_list(made, monkeypatch):
    actions, fake = made[0], made[1]
    real = writes.prepare

    def prepare(client, tool, args):
        if args.get("last_name") == "Bad":
            raise writes.Refused("That one is not possible.")
        return real(client, tool, args)

    monkeypatch.setattr(writes, "prepare", prepare)
    o = Orchestrator(actions.s.model_copy(update={"feature_policy_gate": True}), FakeAdapter(_save("Rao"), _save("Bad"), _save("Iyer"), ModelReply(text="done")))
    first = o.handle("save Rao, Bad and Iyer at Acme", who(), fake)
    last = o.confirm(who(), fake, first.token)
    assert len(fake.writes) == 2 and last.kind == "done" and "not possible" in last.screen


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
