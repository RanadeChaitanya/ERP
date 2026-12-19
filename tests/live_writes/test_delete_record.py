"""Live test of the delete_record tool on the throwaway demo instance: preview, do it, check the record."""

import time

from .common import create, draft_order


def quote(c, data):
    _, out = create(c, "create_draft_quote", {"customer_name": data["customer"], "lines": [{"product": data["product"], "quantity": 2}]})
    return out, c.get(f"/proposals/{out}")["ref"]


def test_delete_record(test_client, data):
    c = test_client
    _, oid = draft_order(c, data)
    create(c, "delete_record", {"record_type": "order", "record_reference": c.get(f"/orders/{oid}")["ref"]})
    assert c.get(f"/orders/{oid}") is None
    qid, ref = quote(c, data)
    create(c, "delete_record", {"record_type": "quote", "record_reference": ref})
    assert c.get(f"/proposals/{qid}") is None
    last = f"Gone{int(time.time())}"
    _, cid = create(c, "create_contact", {"customer_name": data["customer"], "last_name": last})
    create(c, "delete_record", {"record_type": "contact", "record_reference": last})
    assert c.get(f"/contacts/{cid}") is None


def test_delete_an_unused_customer_and_product(test_client, data):
    c = test_client
    cid = create(c, "create_customer", {"name": "Test Delete Customer"})[1]
    pid = create(c, "create_product", {"name": "Test Delete Item", "price": 10, "tax_percent": 18})[1]
    create(c, "delete_record", {"record_type": "customer", "record_reference": "Test Delete Customer"})
    create(c, "delete_record", {"record_type": "product", "record_reference": "Test Delete Item"})
    assert not c.get("/thirdparties", sqlfilters=f"(t.rowid:=:{cid})")
    assert not c.get("/products", sqlfilters=f"(t.rowid:=:{pid})")
