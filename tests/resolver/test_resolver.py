"""A spoken name gives one record, or a question; never a guess."""

import httpx
import pytest

from dolibarr_mcp.dolibarr.client import DolibarrClient, DolibarrError
from dolibarr_mcp.registry.map.classify import blocked_reason
from dolibarr_mcp.registry.registry import load_registry
from dolibarr_mcp.registry.resolver_spec import SPECS
from dolibarr_mcp.resolver.resolver import norm, resolve


@pytest.fixture(scope="module")
def twins(test_client):
    """Two customers with exactly the same name in different towns (throwaway database only)."""
    ids = [test_client.request("POST", "/thirdparties", {"name": "Sharma Industries", "client": 1, "town": t, "code_client": "auto"}) for t in ("Nagpur", "Raipur")]
    yield ids
    for i in ids:
        test_client.request("DELETE", f"/thirdparties/{i}")


def test_exact_match_is_ok(test_client):
    r = resolve(test_client, "thirdparty", "Omkar Engineering Works")
    assert r.status == "ok" and r.record["name"] == "Omkar Engineering Works"


def test_exact_ignores_case_and_company_suffix(test_client):
    r = resolve(test_client, "thirdparty", "omkar engineering works pvt ltd")
    assert r.status == "ok" and r.record["id"] == "15"


def test_a_unique_partial_match_is_ok(test_client):
    r = resolve(test_client, "thirdparty", "Sundaram Pharma")
    assert r.status == "ok" and "Sundaram" in r.record["name"]


def test_similar_names_ask_with_a_distinguishing_detail(test_client):
    r = resolve(test_client, "thirdparty", "Omkar")
    assert r.status == "ambiguous" and len(r.candidates) >= 2
    assert all(c["detail"] for c in r.candidates)  # town shown for every candidate
    assert "Indore" in r.question and r.question.endswith("?")
    assert r.record is None  # never picks one


def test_identical_names_are_still_ambiguous(test_client, twins):
    r = resolve(test_client, "thirdparty", "Sharma Industries")
    assert r.status == "ambiguous" and {c["detail"] for c in r.candidates} >= {"Nagpur", "Raipur"}


def test_a_misspelling_is_never_accepted_on_its_own(test_client):
    r = resolve(test_client, "thirdparty", "Omkar Enginering Works")
    assert r.status == "ambiguous" and r.record is None
    assert any(c["name"] == "Omkar Engineering Works" for c in r.candidates)


def test_no_match(test_client):
    r = resolve(test_client, "thirdparty", "Zzzz Qqqq Holdings")
    assert r.status == "none" and r.question


def test_customer_role_does_not_find_a_supplier_only_record(test_client):
    assert resolve(test_client, "thirdparty", "Sahyadri Fasteners Works", role="customer").status == "none"
    assert resolve(test_client, "thirdparty", "Sahyadri Fasteners Works", role="supplier").status == "ok"


def test_product_by_exact_reference_label_fragment_and_item_number(test_client):
    assert resolve(test_client, "product", "MIS-ABR-001").record["ref"] == "MIS-ABR-001"
    assert resolve(test_client, "product", "flap disc").record["ref"] == "MIS-ABR-002"
    assert resolve(test_client, "product", "item 42").status == "none"  # no reference ends in 42
    many = resolve(test_client, "product", "item 1")  # -001 exists in every product family
    assert many.status == "ambiguous" and len(many.candidates) >= 2


def test_product_misspelling_asks(test_client):
    r = resolve(test_client, "product", "flab disc")
    assert r.status in ("ambiguous", "none") and r.record is None


def test_ok_only_for_exact_or_whole_word_containment(test_client):
    for q in ["Omkar", "Engineering", "Pune", "Traders", "Sundaram Pharma", "Kaveri Tools", "Vaibhav", "Deccan Power Tools Co"]:
        r = resolve(test_client, "thirdparty", q, role="any")
        if r.status == "ok":
            words, name = norm(q), norm(r.record["name"])
            assert all(w in name for w in words), (q, r.record["name"])


def test_a_denied_key_is_an_error_not_an_empty_answer():
    t = httpx.MockTransport(lambda req: httpx.Response(403, json={"error": {"code": 403}}))
    with pytest.raises(DolibarrError) as e:
        resolve(DolibarrClient("k", "http://x/api/index.php", transport=t), "thirdparty", "Acme")
    assert e.value.status == 403


def test_resolver_asks_for_the_minimum_fields_only():
    seen = []

    def h(req):
        seen.append(dict(req.url.params))
        return httpx.Response(404, json={})

    resolve(DolibarrClient("k", "http://x/api/index.php", transport=httpx.MockTransport(h)), "thirdparty", "Acme")
    props = set(seen[0]["properties"].split(","))
    assert props <= {"id", "name", "name_alias", "town", "zip", "code_client", "client", "fournisseur", "status"}
    assert not props & {"email", "phone", "note_private", "idprof1", "tva_intra"}


def test_resolver_specs_use_only_allowed_get_endpoints_that_exist():
    import json

    from dolibarr_mcp.registry.map.generate import SPEC

    ops = {f"{m.upper()} {p}" for p, v in json.loads(SPEC.read_text(encoding="utf-8"))["paths"].items() for m in v}
    for s in SPECS.values():
        assert s.endpoint.method == "GET" and s.endpoint.key in ops and blocked_reason(s.endpoint.method, s.endpoint.path) is None


def test_tool_resolvers_match_the_spec_endpoints():
    for t in load_registry().list():
        for r in t.code.resolvers:
            want = {"thirdparties": SPECS["thirdparty"], "products": SPECS["product"]}[r.resource]
            assert r.endpoint == want.endpoint, (t.name, r.argument)
