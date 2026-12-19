"""Live test of the create_draft_quote tool on the throwaway demo instance: preview, do it, check the record."""

from datetime import datetime

from .common import create, extras, undo


def test_create_draft_quote(test_client, data):
    c = test_client
    p, pid = create(c, "create_draft_quote", {"customer_name": data["customer"], "lines": [{"product": data["product"], "quantity": 3}], "valid_until": "2027-03-15"})
    r = c.get(f"/proposals/{pid}")
    print("DOLIBARR SET:", extras(r, p.body))
    assert int(r.get("status", r.get("statut"))) == 0 and str(r["socid"]) == data["customer_id"]
    assert [(str(l["fk_product"]), float(l["qty"])) for l in r["lines"]] == [(data["product_id"], 3.0)]
    assert datetime.fromtimestamp(int(r["fin_validite"])).date().isoformat() == "2027-03-15"
    undo(c, "proposal", pid, "create_draft_quote")
    assert c.get(f"/proposals/{pid}") is None
