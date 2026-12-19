"""Live test of the validate_order tool on the throwaway demo instance: preview, do it, check the record."""


from .common import create, delete_order, draft_order


def test_validate_order(test_client, data):
    c = test_client
    _, oid = draft_order(c, data)
    stock = lambda: c.get(f"/products/{data['product_id']}", includestockdata=1).get("stock_reel")
    before_order, before_stock = c.get(f"/orders/{oid}"), stock()
    p, _ = create(c, "validate_order", {"order_reference": before_order["ref"]})
    r = c.get(f"/orders/{oid}")
    print("SIDE EFFECTS: ref", before_order["ref"], "->", r["ref"], "| stock", before_stock, "->", stock())
    assert int(r["statut"]) == 1 and r["ref"] != before_order["ref"]
    assert f"{float(r['total_ttc']):,.2f}" in p.preview
    delete_order(c, oid)
    assert c.get(f"/orders/{oid}") is None
