"""Live test of the close_order tool on the throwaway demo instance: preview, do it, check the record."""

from .common import create, draft_order


def test_close_order(test_client, data):
    c = test_client
    _, oid = draft_order(c, data)
    create(c, "validate_order", {"order_reference": c.get(f"/orders/{oid}")["ref"]})
    create(c, "close_order", {"order_reference": c.get(f"/orders/{oid}")["ref"]})
    assert int(c.get(f"/orders/{oid}")["statut"]) == 3
