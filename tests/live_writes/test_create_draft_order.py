"""Live test of the create_draft_order tool on the throwaway demo instance: preview, do it, check the record."""

from datetime import datetime

from .common import draft_order, extras, undo


def test_create_draft_order(test_client, data):
    c = test_client
    p, oid = draft_order(c, data)
    r = c.get(f"/orders/{oid}")
    print("DOLIBARR SET:", extras(r, p.body))
    assert int(r["statut"]) == 0 and str(r["socid"]) == data["customer_id"]
    assert [(str(l["fk_product"]), float(l["qty"])) for l in r["lines"]] == [(data["product_id"], 2.0)]
    assert datetime.fromtimestamp(int(r["delivery_date"])).date().isoformat() == "2027-03-01"
    assert data["customer"] in p.preview and "2027-03-01" in p.preview
    undo(c, "order", oid, "create_draft_order")
    assert c.get(f"/orders/{oid}") is None
