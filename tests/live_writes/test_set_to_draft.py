"""Live test of the set_to_draft tool on the throwaway demo instance: preview, do it, check the record."""

from .common import create, delete_order, draft_order


def test_set_to_draft_for_an_order_and_a_quote(test_client, data):
    c = test_client
    _, oid = draft_order(c, data)
    c.request("POST", f"/orders/{oid}/validate", {"idwarehouse": 0, "notrigger": 0})
    create(c, "set_to_draft", {"record_type": "order", "record_reference": c.get(f"/orders/{oid}")["ref"]})
    assert int(c.get(f"/orders/{oid}")["statut"]) == 0
    delete_order(c, oid)
    _, qid = create(c, "create_draft_quote", {"customer_name": data["customer"], "lines": [{"product": data["product"], "quantity": 1}]})
    c.request("POST", f"/proposals/{qid}/validate", {"notrigger": 0})
    create(c, "set_to_draft", {"record_type": "quote", "record_reference": c.get(f"/proposals/{qid}")["ref"]})
    assert int(c.get(f"/proposals/{qid}")["statut"]) == 0
    c.request("DELETE", f"/proposals/{qid}")
