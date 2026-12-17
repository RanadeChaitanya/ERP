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
