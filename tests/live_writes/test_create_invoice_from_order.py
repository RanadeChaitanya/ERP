"""Live test of the create_invoice_from_order tool on the throwaway demo instance: preview, do it, check the record."""


from .common import create, delete_order, draft_order, extras


def test_create_invoice_from_order(test_client, data):
    c = test_client
    _, oid = draft_order(c, data)
    create(c, "validate_order", {"order_reference": c.get(f"/orders/{oid}")["ref"]})
    order = c.get(f"/orders/{oid}")
    p = create(c, "create_invoice_from_order", {"order_reference": order["ref"]})
    p, out = p
    import ast

    iid = str(ast.literal_eval(out)["id"]) if out.startswith("{") else out
    inv = c.get(f"/invoices/{iid}")
    print("SIDE EFFECTS: order billed", order.get("billed"), "->", c.get(f"/orders/{oid}").get("billed"), "| invoice status", inv.get("status"))
    print("DOLIBARR SET:", extras(inv, {}))
    assert int(inv.get("status", inv.get("statut"))) == 0 and str(inv["socid"]) == data["customer_id"]
    assert float(inv["total_ttc"]) == float(order["total_ttc"]) and f"{float(order['total_ttc']):,.2f}" in p.preview
    c.request("DELETE", f"/invoices/{iid}")
    delete_order(c, oid)
    assert c.get(f"/invoices/{iid}") is None
