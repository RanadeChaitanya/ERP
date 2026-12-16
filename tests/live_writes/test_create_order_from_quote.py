from .common import create, undo


def test_create_order_from_quote(test_client, data):
    c = test_client
    _, qid = create(c, "create_draft_quote", {"customer_name": data["customer"], "lines": [{"product": data["product"], "quantity": 3}]})
    q = c.get(f"/proposals/{qid}")
    p, out = create(c, "create_order_from_quote", {"quote_reference": q["ref"]})
    oid = str(c.get("/orders", sortfield="t.rowid", sortorder="DESC", limit=1)[0]["id"])
    o = c.get(f"/orders/{oid}")
    print("RESULT:", out[:80], "| quote status", c.get(f"/proposals/{qid}").get("status"))
    assert int(o["statut"]) == 0 and str(o["socid"]) == data["customer_id"] and float(o["total_ttc"]) == float(q["total_ttc"])
    assert [float(l["qty"]) for l in o["lines"]] == [3.0] and f"{float(q['total_ttc']):,.2f}" in p.preview
    undo(c, "order", oid, "create_order_from_quote")
    assert c.get(f"/orders/{oid}") is None
    undo(c, "proposal", qid, "create_draft_quote")
