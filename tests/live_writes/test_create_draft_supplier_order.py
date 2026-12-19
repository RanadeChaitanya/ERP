"""Live test of the create_draft_supplier_order tool on the throwaway demo instance: preview, do it, check the record."""


import pytest

from .common import create, extras, undo

pytestmark = pytest.mark.skip(reason="module switched off in the sales-flow MVP")


def test_create_draft_supplier_order(test_client, data):
    c = test_client
    p, sid = create(c, "create_draft_supplier_order", {"supplier_name": data["supplier"], "lines": [{"product": data["product"], "quantity": 5}]})
    r = c.get(f"/supplierorders/{sid}")
    print("DOLIBARR SET:", extras(r, p.body))
    assert int(r.get("status", r.get("statut"))) == 0 and str(r["socid"]) == str(p.body["socid"])
    assert [(str(l["fk_product"]), float(l["qty"])) for l in r["lines"]] == [(data["product_id"], 5.0)]
    undo(c, "supplier_order", sid, "create_draft_supplier_order")
    assert c.get(f"/supplierorders/{sid}") is None
