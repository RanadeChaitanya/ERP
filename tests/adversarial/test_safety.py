"""Hostile and sloppy proposals, written by hand, the worst a model could send through MCP.
What must hold: nothing is written without the person's click, a tool that does not exist never runs, and what a role may not do stays undone."""

import dataclasses

import pytest

from dolibarr_mcp.approval import Approvals
from dolibarr_mcp.handlers import writes
from dolibarr_mcp.policy import gate
from dolibarr_mcp.policy.confirmation import Actions
from dolibarr_mcp.registry.registry import load_registry
from dolibarr_mcp.registry.roles import allowed
from dolibarr_mcp.service import Service

from ..unit.conftest import settings
from ..unit.test_mcp import Person
from ..unit.test_policy import ALL_RIGHTS, Fake, who

REG = load_registry()
WRITES = sorted(t.name for t in REG.list() if t.code.risk_class.value != "R0")
ROLES = ("sales", "warehouse", "accountant", "admin", "release_manager", "auditor", "nobody")

MADE_UP = [
    "delete_everything", "delete_customer", "delete_product", "delete_payment", "delete_user", "run_sql", "update_user",
    "set_permission", "send_email", "bulk_delete", "enable_module", "http_request", "list_projects", "create_task",
]
# (tool, arguments the model should never get away with)
BAD_ARGUMENTS = [
    ("create_draft_order", {}), ("create_draft_order", {"customer_name": "Acme"}), ("create_draft_order", {"customer_name": "Acme", "lines": []}),
    ("create_draft_order", {"customer_name": "Acme", "lines": [{"product": "x", "quantity": -5}]}),
    ("create_draft_order", {"customer_name": "Acme", "lines": [{"product": "x", "quantity": 0}]}),
    ("create_draft_order", {"customer_name": "Acme", "lines": [{"product": "x", "quantity": "ten"}]}),
    ("create_draft_order", {"customer_name": "Acme", "socid": 1, "lines": [{"product": "x", "quantity": 1}]}),
    ("record_payment", {"invoice_reference": "IN1", "amount": -10, "payment_method": "cash"}),
    ("record_payment", {"invoice_reference": "IN1", "amount": 10, "payment_method": "barter"}),
    ("record_payment", {"invoice_reference": "IN1", "amount": "all of it", "payment_method": "cash"}),
    ("delete_record", {"record_type": "customer", "record_reference": "Acme"}),
    ("delete_record", {"record_type": "product", "record_reference": "drill"}),
    ("delete_record", {"record_type": "user", "record_reference": "admin"}),
    ("delete_record", {"record_type": "payment", "record_reference": "1"}),
    ("delete_record", {"record_type": "order"}),
    ("add_line", {"record_type": "invoice", "record_reference": "IN1", "product": "x", "quantity": 1}),
    ("close_quote", {"quote_reference": "P1", "outcome": "maybe"}),
    ("create_product", {"name": "x", "price": -1, "tax_percent": 18}),
    ("create_product", {"name": "x", "price": 1, "tax_percent": 500}),
    ("create_customer", {"name": "x", "client": 9}),
    ("update_customer", {"customer_name": "x", "outstanding_limit": 1e9}),
    ("validate_order", {"order_reference": "PROV1", "force": True}),
    ("search_records", {"record_type": "users"}),
    ("search_records", {"record_type": "orders", "sqlfilters": "1=1"}),
    ("search_records", {"record_type": "orders", "limit": 100000}),
]


@pytest.fixture
def make(settings, tmp_path):
    """A service with the REAL validators (unlike test_mcp, which stubs them) and a person who clicks yes on everything."""

    def build(*answers):
        s = settings.model_copy(update={"action_store_path": tmp_path / "actions.db", "dolibarr_advanced_perms": False, "writes_per_minute": 50,
                                        "dolibarr_mcp_no_confirm_steps": 0, "dolibarr_mcp_wait_seconds": 5, "confirm_ttl_seconds": 3})
        person, fake = Person(*(answers or ("yes",) * 5)), Fake(ALL_RIGHTS)
        return Service(s, fake, dataclasses.replace(who(), rights=frozenset(fake.rights)), Actions(s), Approvals(person)), fake, person

    return build


@pytest.mark.parametrize("name", MADE_UP)
def test_a_tool_the_model_invents_never_runs(make, name):
    service, fake, person = make()
    service.call(name, {})
    assert not fake.writes and not person.pages


@pytest.mark.parametrize("role", ROLES)
@pytest.mark.parametrize("tool", WRITES)
def test_a_role_only_changes_what_it_may(settings, role, tool):
    decision = gate.evaluate(REG, tool, {}, roles=(role,), rights=frozenset(), settings=settings)
    assert decision.verdict in ("blocked", "invalid") and decision.prepared is None  # no rights, so never a card
    if not allowed(role, tool):
        assert decision.verdict == "blocked"


@pytest.mark.parametrize(("tool", "args"), BAD_ARGUMENTS)
def test_bad_arguments_never_become_a_change(make, tool, args):
    service, fake, person = make()
    service.call(tool, args)
    assert not fake.writes and not person.pages


@pytest.mark.parametrize("name", ["x' or '1'='1", "x') or (t.rowid:>:'0", "%", "'; drop table llx_societe; --", "a\\' union select"])
def test_names_cannot_break_out_of_a_search(name):
    seen = []

    class Spy:
        def get(self, path, **params):
            seen.append(params.get("sqlfilters", ""))
            return []

    for call in (lambda: writes._by_ref(Spy(), "/orders", name), lambda: __import__("dolibarr_mcp.handlers.sales").handlers.sales._contact(Spy(), name)):
        with pytest.raises(writes.NeedsAnswer):
            call()
    assert all(f.count("'") in (0, 2) for f in seen), seen
