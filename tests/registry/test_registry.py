"""The registry's own rules: names, risk classes, rights and what the model is allowed to see."""

import json
import re

import jsonschema
import pytest
from pydantic import ValidationError

from dolibarr_mcp.registry.export import available_sections, index_text, model_tools
from dolibarr_mcp.registry.map.chains import CHAINS
from dolibarr_mcp.registry.map.classify import DELETABLE, blocked_reason
from dolibarr_mcp.registry.map.generate import OUT, SPEC
from dolibarr_mcp.registry.models import CodeOnlyConfig, Endpoint, RiskClass
from dolibarr_mcp.registry.registry import KNOWN_VALIDATORS, Registry, RegistryError, load_registry, validate_tool
from dolibarr_mcp.registry.tools._base import ep, obj, reads, s, tool

REG = load_registry()
SPEC_JSON = json.loads(SPEC.read_text(encoding="utf-8"))
INDEX = json.loads((OUT / "capability_index.json").read_text(encoding="utf-8"))


def good_read(**over):
    kw = dict(name="find_thing", description="Use to look something up. Do not use to create it.", arguments=obj({"thing_name": s("Name of the thing", "Widget")}, ["thing_name"]))
    kw.update(over)
    return tool(kw.pop("name"), kw.pop("description"), kw.pop("arguments"), **reads(required_rights=["societe.lire"], dolibarr_endpoint=ep("GET", "/thirdparties")))


# ---- 1. load test ----------------------------------------------------------------------------------------------
def test_all_planned_tools_are_registered_with_the_right_classes():
    by = {c: sorted(t.name for t in REG.list() if t.code.risk_class.value == c) for c in ("R0", "R1", "R2")}
    assert by["R0"] == sorted(
        [
            "find_customer",
            "search_records",
            "write_report",
            "open_screen",
            "get_customer_summary",
            "check_stock",
            "get_product_info",
            "list_open_orders",
            "get_order",
            "list_unpaid_invoices",
            "todays_agenda",
            "list_contacts",
            "get_invoice",
            "list_quotes",
            "list_stock_movements",
            "list_supplier_orders",
            "list_projects",
            "list_tasks",
        ]
    )
    assert by["R1"] == sorted(
        [
            "create_customer",
            "update_customer",
            "update_contact",
            "create_product",
            "update_product_price",
            "add_line",
            "change_line",
            "reschedule_event",
            "create_draft_order",
            "create_draft_quote",
            "create_agenda_event",
            "add_note_to_record",
            "create_contact",
            "create_task",
            "create_draft_supplier_order",
            "create_order_from_quote",
            "create_draft_invoice",
        ]
    )
    assert by["R2"] == sorted([
            "validate_quote",
            "close_quote",
            "close_order",
            "delete_record",
            "remove_line","validate_order", "create_invoice_from_order", "record_payment", "validate_invoice",
            "create_pdf", "adjust_stock", "reopen_order", "set_to_draft", "mark_invoice", "set_delivery_date",
            "create_warehouse", "update_warehouse", "create_bank_account", "transfer_between_accounts", "add_bank_entry", "remove_bank_entry", "set_sales_rep",
            "add_customer_discount", "merge_customers", "mark_order_billed", "assign_contact", "update_product"])


def test_every_tool_has_every_required_field():
    for t in REG.list():
        assert t.model_view.description.strip(), t.name
        assert t.model_view.arguments["type"] == "object", t.name
        assert t.code.required_rights and t.code.dolibarr_endpoint, t.name
        assert t.code.risk_class in (RiskClass.R0, RiskClass.R1, RiskClass.R2), t.name
        if t.code.risk_class is not RiskClass.R0:
            assert t.code.preview_template, t.name
        if t.code.risk_class is RiskClass.R1:
            assert t.code.undo_recipe, t.name
        assert validate_tool(t) == [], t.name
        jsonschema.Draft202012Validator.check_schema(t.model_view.arguments)


def test_enabled_tools_are_callable_and_disabled_ones_are_planned():
    for t in REG.list():
        assert t.code.status == ("callable" if t.code.enabled else "planned"), t.name
        if t.code.risk_class is RiskClass.R0:
            assert t.code.enabled, t.name  # which writes are enabled is checked in test_enabled.py


def test_deny_by_default():
    with pytest.raises(RegistryError):
        REG.get("delete_order")


@pytest.mark.parametrize(
    "mutate,why",
    [
        (lambda kw: kw.update(description=""), "empty description"),
        (lambda kw: kw.update(description="Looks something up."), "no when-not clause"),
        (lambda kw: kw.update(arguments=obj({"customer_id": s("Dolibarr id", "17")})), "database id argument"),
        (lambda kw: kw.update(arguments=obj({"thing": {"type": "string", "description": "x"}})), "missing example"),
        (lambda kw: kw.update(arguments=obj({"thing": {"type": "string", "examples": ["x"]}})), "missing field description"),
    ],
)
def test_registry_fails_loudly_on_a_bad_tool(mutate, why):
    kw = dict(name="find_thing", description="Use to look something up. Do not use to create it.", arguments=obj({"thing_name": s("Name of the thing", "Widget")}))
    mutate(kw)
    t = tool(kw["name"], kw["description"], kw["arguments"], **reads(required_rights=["societe.lire"], dolibarr_endpoint=ep("GET", "/thirdparties")))
    with pytest.raises(RegistryError):
        Registry().register(t)


def test_write_without_preview_or_risk_data_cannot_even_be_built():
    with pytest.raises(ValidationError):
        CodeOnlyConfig(
            risk_class="R1", required_rights=["x.y"], dolibarr_endpoint=ep("POST", "/orders"), idempotent=False, enabled=False, introduced_in_phase=2, status="planned"
        )  # no preview_template
    with pytest.raises(ValidationError):
        CodeOnlyConfig(
            risk_class="R0", required_rights=["x.y"], dolibarr_endpoint=ep("GET", "/orders"), idempotent=True, enabled=True, introduced_in_phase=1, status="planned"
        )  # planned must not be enabled


def test_validators_named_in_tools_are_known():
    for t in REG.list():
        assert set(t.code.validators) <= KNOWN_VALIDATORS


def test_no_two_descriptions_overlap():
    load_registry()  # raises on overlap


# ---- 2. leak test ----------------------------------------------------------------------------------------------
def _exports():
    return json.dumps(model_tools(REG, include_planned=True)), index_text(None)


def test_model_view_has_only_name_description_arguments():
    for item in model_tools(REG, include_planned=True):
        assert set(item) == {"type", "function"}
        assert set(item["function"]) == {"name", "description", "parameters"}


def test_no_code_only_value_leaks_into_anything_the_model_sees():
    tools_json, index = _exports()
    for blob in (tools_json, index):
        assert not re.search(r"\bR[0-3]\b", blob), "risk class leaked"
        for t in REG.list():
            c = t.code
            for right in c.required_rights:
                assert right not in blob, f"right {right} leaked"
            for e in [c.dolibarr_endpoint, *c.supporting_endpoints]:
                assert f"{e.method} {e.path}" not in blob and f"/api/index.php{e.path}" not in blob, e.key
            for v in c.validators:
                assert v not in blob, f"validator {v}"
            if c.preview_template:
                assert c.preview_template not in blob
    for banned in ("preview_template", "undo_recipe", "required_rights", "dolibarr_endpoint", "risk_class", "validators", "resolvers", "idempotent", "introduced_in_phase"):
        assert banned not in tools_json and banned not in index


def test_full_paths_with_parameters_never_reach_the_model():
    tools_json, index = _exports()
    for t in REG.list():
        for e in [t.code.dolibarr_endpoint, *t.code.supporting_endpoints]:
            if "{" in e.path:
                assert e.path not in tools_json and e.path not in index


# ---- 3. R3 test ------------------------------------------------------------------------------------------------
def test_r3_cannot_be_registered_as_a_tool_class():
    with pytest.raises(ValidationError):
        CodeOnlyConfig(
            risk_class="R3",
            required_rights=["x.y"],
            dolibarr_endpoint=ep("GET", "/orders"),
            preview_template="x",
            idempotent=False,
            enabled=False,
            introduced_in_phase=3,
            status="planned",
        )


BLOCKED = [e for e in INDEX if e["status"] == "blocked"]


def test_blocked_set_is_not_empty_and_covers_every_delete_and_every_users_setup_login_op():
    assert BLOCKED
    ops = {(e["method"], e["path"]) for e in BLOCKED}
    for p, item in SPEC_JSON["paths"].items():
        for m in item:
            if (m == "delete" and p not in DELETABLE) or p.strip("/").split("/")[0] in ("users", "setup", "login"):
                if m in ("get", "post", "put", "delete"):
                    assert (m.upper(), p) in ops, (m, p)


@pytest.mark.parametrize("entry", BLOCKED, ids=lambda e: f"{e['method']} {e['path']}")
def test_a_tool_on_any_blocked_operation_is_refused(entry):
    t = tool(
        "do_blocked_thing",
        "Use to do it. Do not use otherwise.",
        obj({"thing": s("A thing", "x")}),
        **reads(required_rights=["societe.lire"], dolibarr_endpoint=Endpoint(method=entry["method"], path=entry["path"])),
    )
    with pytest.raises(RegistryError, match="blocked"):
        Registry().register(t)


def test_no_registered_tool_touches_a_blocked_operation():
    for t in REG.list():
        for e in [t.code.dolibarr_endpoint, *t.code.supporting_endpoints]:
            assert blocked_reason(e.method, e.path) is None, (t.name, e.key)


def test_undo_endpoints_are_blocked_for_the_model_so_only_our_undo_handler_may_use_them():
    for t in REG.list():
        if t.code.undo_recipe and t.code.undo_recipe.endpoint.method == "DELETE":
            path = t.code.undo_recipe.endpoint.path
            assert path in DELETABLE or blocked_reason("DELETE", path)


# ---- 4. map test -----------------------------------------------------------------------------------------------
def _spec_ops():
    return {f"{m.upper()} {p}" for p, v in SPEC_JSON["paths"].items() for m in v if m in ("get", "post", "put", "delete")}


def test_every_tool_endpoint_exists_in_the_live_specification():
    ops = _spec_ops()
    missing = [
        (t.name, e.key)
        for t in REG.list()
        for e in [t.code.dolibarr_endpoint, *t.code.supporting_endpoints, *([t.code.undo_recipe.endpoint] if t.code.undo_recipe else [])]
        if e.key not in ops
    ]
    assert not missing, missing


def test_tools_map_to_index_entries_with_the_right_status():
    by_key = {f"{e['method']} {e['path']}": e for e in INDEX}
    for t in REG.list():
        e = by_key[t.code.dolibarr_endpoint.key]
        if t.name in ("search_records", "write_report", "set_delivery_date", "update_product", "open_screen"):  # share an endpoint with a narrower tool (add_note_to_record has PUT /orders/{id})
            continue
        assert e["tool"] == t.name, (t.name, e["tool"])
        assert e["status"] == ("callable" if t.code.status == "callable" else "planned"), t.name


def test_index_covers_every_spec_operation_exactly_once():
    assert len(INDEX) == len(_spec_ops())
    assert len({e["op"] for e in INDEX}) == len(INDEX)


# ---- chains ----------------------------------------------------------------------------------------------------
def test_chains_use_registered_tools_and_real_arguments():
    for c in CHAINS:
        assert c.steps
        for st in c.steps:
            assert st.tool in REG, (c.name, st.tool)
            props = REG.get(st.tool).model_view.arguments["properties"]
            for arg, src in st.takes.items():
                assert arg in props, (c.name, st.tool, arg)
                assert src == "user" or src.split(".")[0] in {x.tool for x in c.steps}, (c.name, src)
        order = [x.tool for x in c.steps]
        for st in c.steps:  # a step can only take data from an EARLIER step
            for src in st.takes.values():
                if src != "user":
                    assert order.index(src.split(".")[0]) < order.index(st.tool)


# ---- 5 and 6: coverage and size ---------------------------------------------------------------------------------
def test_coverage_numbers_add_up():
    cov = json.loads((OUT / "coverage.json").read_text())
    assert sum(cov["by_status"].values()) == cov["operations"] == len(_spec_ops())
    assert cov["by_status"]["blocked"] == len(BLOCKED)


def test_each_section_is_small_enough_to_load_on_demand():
    sizes = json.loads((OUT / "sizes.json").read_text())
    assert sizes["overview"]["tokens_est"] <= 700  # was 600 before 12 tools were added to the section lines (measured 662)
    assert all(v["tokens_est"] <= 2500 for v in sizes["sections"].values())
    assert set(available_sections()) == set(sizes["sections"])
