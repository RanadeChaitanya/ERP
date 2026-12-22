"""Live test of the create_draft_invoice tool on the throwaway demo instance: preview, do it, check the record."""

from .common import create


def test_create_draft_invoice_from_lines_and_from_an_accepted_quote(test_client, data):
    c = test_client
    p, out = create(c, "create_draft_invoice", {"customer_name": data["customer"], "lines": [{"product": data["product"], "quantity": 3}]})
    inv = c.get(f"/invoices/{out}")
    assert int(inv["status"]) == 0 and str(inv["socid"]) == data["customer_id"] and [float(x["qty"]) for x in inv["lines"]] == [3.0]
    c.request("DELETE", f"/invoices/{out}")
    _, qid = create(c, "create_draft_quote", {"customer_name": data["customer"], "lines": [{"product": data["product"], "quantity": 2}]})
    import pytest

    from dolibarr_mcp.handlers.writes import Refused
    with pytest.raises(Refused, match="not accepted"):
        create(c, "create_draft_invoice", {"quote_reference": c.get(f"/proposals/{qid}")["ref"]})
    c.request("POST", f"/proposals/{qid}/validate", {"notrigger": 0})
    c.request("POST", f"/proposals/{qid}/close", {"status": 2, "notrigger": 0})
    q = c.get(f"/proposals/{qid}")
    _, out = create(c, "create_draft_invoice", {"quote_reference": q["ref"]})
    inv = c.get(f"/invoices/{out}")
    assert int(inv["status"]) == 0 and float(inv["total_ttc"]) == float(q["total_ttc"]) and len(inv["lines"]) == 1
    c.request("DELETE", f"/invoices/{out}")
    c.request("POST", f"/proposals/{qid}/settodraft", {})
    c.request("DELETE", f"/proposals/{qid}")


def test_lines_of_a_draft_invoice_can_be_added_changed_and_removed(test_client, data):
    c = test_client
    _, iid = create(c, "create_draft_invoice", {"customer_name": data["customer"], "lines": [{"product": data["product"], "quantity": 1}]})
    ref = c.get(f"/invoices/{iid}")["ref"]
    other = next(p for p in c.get("/products", limit=10) if str(p["id"]) != data["product_id"] and str(p.get("type")) == "0")["ref"]
    create(c, "add_line", {"record_type": "invoice", "record_reference": ref, "product": other, "quantity": 2})
    assert len(c.get(f"/invoices/{iid}")["lines"]) == 2
    create(c, "change_line", {"record_type": "invoice", "record_reference": ref, "product": other, "quantity": 5})
    assert sorted(float(x["qty"]) for x in c.get(f"/invoices/{iid}")["lines"]) == [1.0, 5.0]
    create(c, "remove_line", {"record_type": "invoice", "record_reference": ref, "product": other})
    assert len(c.get(f"/invoices/{iid}")["lines"]) == 1
    c.request("DELETE", f"/invoices/{iid}")
