"""Live test of the change_line tool on the throwaway demo instance: preview, do it, check the record."""

from .common import create, draft_order


def quote(c, data):
    _, out = create(c, "create_draft_quote", {"customer_name": data["customer"], "lines": [{"product": data["product"], "quantity": 2}]})
    return out, c.get(f"/proposals/{out}")["ref"]


def test_change_line(test_client, data):
    c = test_client
    for kind, path in (("order", "/orders"), ("quote", "/proposals")):
        oid = draft_order(c, data)[1] if kind == "order" else quote(c, data)[0]
        before = c.get(f"{path}/{oid}")
        create(c, "change_line", {"record_type": kind, "record_reference": before["ref"], "product": data["product"], "quantity": 7})
        after = c.get(f"{path}/{oid}")["lines"][0]
        assert float(after["qty"]) == 7 and float(after["subprice"]) == float(before["lines"][0]["subprice"])
        assert float(after["tva_tx"]) == float(before["lines"][0]["tva_tx"]) and str(after["fk_product"]) == data["product_id"]
        c.request("DELETE", f"{path}/{oid}")
