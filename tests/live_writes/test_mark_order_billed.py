"""Live test of the mark_order_billed tool on the throwaway demo instance: preview, do it, check the record."""

from .common import create, delete_order, draft_order


def test_mark_an_order_billed(test_client, data):
    c = test_client
    _, oid = draft_order(c, data)
    c.request("POST", f"/orders/{oid}/validate", {"idwarehouse": 0})
    ref = c.get(f"/orders/{oid}")["ref"]
    create(c, "mark_order_billed", {"order_reference": ref})
    assert str(c.get(f"/orders/{oid}").get("billed") or c.get(f"/orders/{oid}").get("facturee")) in ("1", "True")
    delete_order(c, oid)
