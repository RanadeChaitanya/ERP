"""Live test of the mark_invoice tool on the throwaway demo instance: preview, do it, check the record."""

from .common import create


def test_mark_an_invoice_paid_and_unpaid(test_client, data):
    c = test_client
    _, iid = create(c, "create_draft_invoice", {"customer_name": data["customer"], "lines": [{"product": data["product"], "quantity": 1}]})
    c.request("POST", f"/invoices/{iid}/validate", {"idwarehouse": 0, "notrigger": 0})
    ref = c.get(f"/invoices/{iid}")["ref"]
    p, _ = create(c, "mark_invoice", {"invoice_reference": ref, "state": "paid"})
    assert p.warnings and int(c.get(f"/invoices/{iid}")["status"]) == 2
    create(c, "mark_invoice", {"invoice_reference": ref, "state": "unpaid"})
    assert int(c.get(f"/invoices/{iid}")["status"]) == 1
    c.request("POST", f"/invoices/{iid}/settodraft", {"idwarehouse": 0})
    c.request("DELETE", f"/invoices/{iid}")
