"""Live test of the reopen_order tool on the throwaway demo instance: preview, do it, check the record."""

import pytest

from dolibarr_mcp.handlers.writes import Refused

from .common import create, delete_order, draft_order


def test_reopen_a_closed_order(test_client, data):
    c = test_client
    _, oid = draft_order(c, data)
    ref = c.get(f"/orders/{oid}")["ref"]
    with pytest.raises(Refused, match="not closed"):
        create(c, "reopen_order", {"order_reference": ref})
    c.request("POST", f"/orders/{oid}/validate", {"idwarehouse": 0, "notrigger": 0})
    c.request("POST", f"/orders/{oid}/close", {"notrigger": 0})
    assert int(c.get(f"/orders/{oid}")["statut"]) == 3
    create(c, "reopen_order", {"order_reference": c.get(f"/orders/{oid}")["ref"]})
    assert int(c.get(f"/orders/{oid}")["statut"]) == 1
    delete_order(c, oid)
