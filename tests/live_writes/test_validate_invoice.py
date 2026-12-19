"""Live test of the validate_invoice tool on the throwaway demo instance: preview, do it, check the record."""

import ast

from .common import create, draft_order


def test_validate_invoice(test_client, data):
    c = test_client
    _, oid = draft_order(c, data)
    create(c, "validate_order", {"order_reference": c.get(f"/orders/{oid}")["ref"]})
    _, out = create(c, "create_invoice_from_order", {"order_reference": c.get(f"/orders/{oid}")["ref"]})
    iid = str(ast.literal_eval(out)["id"]) if out.startswith("{") else out
    before = c.get(f"/invoices/{iid}")
    p, _ = create(c, "validate_invoice", {"invoice_reference": before["ref"]})
    after = c.get(f"/invoices/{iid}")
    assert int(after["statut"]) == 1 and after["ref"] != before["ref"]
    assert f"{float(after['total_ttc']):,.2f}" in p.preview
