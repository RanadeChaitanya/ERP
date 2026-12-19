"""Live test of the add_line tool on the throwaway demo instance: preview, do it, check the record."""

from .common import create, draft_order


def quote(c, data):
    _, out = create(c, "create_draft_quote", {"customer_name": data["customer"], "lines": [{"product": data["product"], "quantity": 2}]})
    return out, c.get(f"/proposals/{out}")["ref"]


def test_add_line(test_client, data):
    c = test_client
    for kind, path in (("order", "/orders"), ("quote", "/proposals")):
        oid, ref = draft_order(c, data)[1], None
        if kind == "quote":
            oid, ref = quote(c, data)
        ref = ref or c.get(f"/orders/{oid}")["ref"]
        create(c, "add_line", {"record_type": kind, "record_reference": ref, "product": data["product"], "quantity": 3})
        assert len(c.get(f"{path}/{oid}")["lines"]) == 2
        c.request("DELETE", f"{path}/{oid}")
