"""Every read handler against the demo instance, as a real demo user. No model involved."""

from datetime import date

import httpx
import pytest

from app.dolibarr.client import DolibarrClient
from app.handlers.reads import HANDLERS, run_read
from app.handlers.writes import NeedsAnswer
from app.registry.registry import load_registry

from .test_live_auth import URL, passwords  # noqa: F401


@pytest.fixture(scope="module")
def erp(passwords):  # noqa: F811
    login = {"login": "demo_admin", "password": passwords["demo_admin"]}
    key = httpx.post(URL + "/login", json=login, timeout=60).json()["success"]["token"]
    return DolibarrClient(key, base_url=URL)


def first(erp, path, **params):
    return erp.get(path, limit=1, **params)[0]


def test_every_enabled_read_tool_has_a_handler():
    reads = {t.name for t in load_registry().list() if t.code.risk_class.value == "R0" and t.code.enabled}
    assert reads == set(HANDLERS)


def test_each_handler_answers_from_live_data(erp):
    order, invoice = first(erp, "/orders"), first(erp, "/invoices", status="unpaid")
    product, supplier = first(erp, "/products"), first(erp, "/thirdparties", mode=4)
    cases = {
        "find_customer": ({"customer_name": "Sharma"}, "Sharma Traders"),
        "get_customer_summary": ({"customer_name": "Sharma Traders"}, "open orders"),
        "get_product_info": ({"product": product["ref"]}, product["ref"]),
        "check_stock": ({"product": product["ref"]}, "units on hand"),
        "list_open_orders": ({}, "pen orders"),
        "get_order": ({"order_reference": order["ref"]}, order["ref"]),
        "list_unpaid_invoices": ({"overdue_only": True}, "verdue invoices"),
        "get_invoice": ({"invoice_reference": invoice["ref"]}, "still to pay"),
        "list_quotes": ({}, "Quotes"),
        "list_contacts": ({"customer_name": "Sharma Traders"}, "ontacts"),
        "list_stock_movements": ({"product": product["ref"], "limit": 3}, "tock movements"),
        "list_supplier_orders": ({"supplier_name": supplier["name"]}, "upplier orders"),
        "list_projects": ({}, "rojects"),
        "list_tasks": ({}, "asks"),
        "todays_agenda": ({"date": date.today().isoformat()}, "genda"),
    }
    assert set(cases) == set(HANDLERS)
    for tool, (args, expected) in cases.items():
        out = run_read(erp, tool, args)
        assert expected in out.screen and out.spoken, (tool, out.screen)


def test_the_agenda_date_filter_really_selects_that_day(test_client):
    erp = test_client  # the demo admin user only sees their own events; this key sees all
    event = first(erp, "/agendaevents", sortfield="t.id", sortorder="DESC")
    day = date.fromtimestamp(int(event["datep"])).isoformat()
    assert "Nothing" not in run_read(erp, "todays_agenda", {"date": day}).screen
    assert "Nothing" in run_read(erp, "todays_agenda", {"date": "1999-01-01"}).screen


def test_contact_details_are_not_in_what_the_model_sees(erp):
    contact = first(erp, "/contacts")
    name = erp.get(f"/thirdparties/{contact['socid']}")["name"]
    try:
        out = run_read(erp, "list_contacts", {"customer_name": name})
    except NeedsAnswer:
        pytest.skip("that company name is ambiguous or not a customer")
    assert "@" not in out.data and "+91" not in out.data


def test_credit_notes_are_not_listed_as_unpaid(erp):
    credit = erp.get("/invoices", status="unpaid", sqlfilters="(t.type:=:2)")
    assert credit, "seed data has no open credit note"
    out = run_read(erp, "list_unpaid_invoices", {})
    assert not [c["ref"] for c in credit if c["ref"] in out.screen]
