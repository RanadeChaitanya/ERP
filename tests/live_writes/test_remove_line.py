"""Live test of the remove_line tool on the throwaway demo instance: preview, do it, check the record."""

from .common import create, draft_order


def quote(c, data):
    _, out = create(c, "create_draft_quote", {"customer_name": data["customer"], "lines": [{"product": data["product"], "quantity": 2}]})
    return out, c.get(f"/proposals/{out}")["ref"]


def test_remove_line(test_client, data):
    c = test_client
    for kind, path in (("order", "/orders"), ("quote", "/proposals")):
        oid = draft_order(c, data)[1] if kind == "order" else quote(c, data)[0]
        create(c, "remove_line", {"record_type": kind, "record_reference": c.get(f"{path}/{oid}")["ref"], "product": data["product"]})
        assert not c.get(f"{path}/{oid}")["lines"]
        c.request("DELETE", f"{path}/{oid}")
