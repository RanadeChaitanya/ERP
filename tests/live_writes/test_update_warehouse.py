"""Live test of the update_warehouse tool on the throwaway demo instance: preview, do it, check the record."""

import pytest

from dolibarr_mcp.handlers.writes import NeedsAnswer, prepare


def test_update_a_warehouse_needs_something_to_change(test_client, data):
    c = test_client
    with pytest.raises(NeedsAnswer):
        prepare(c, "update_warehouse", {"warehouse": c.get("/warehouses", limit=1)[0]["label"]})
