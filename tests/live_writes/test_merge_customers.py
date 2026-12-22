"""Live test of the merge_customers tool on the throwaway demo instance: preview, do it, check the record."""

import pytest

from dolibarr_mcp.handlers.writes import Refused

from .common import create


def test_merge_a_duplicate_customer_into_the_one_to_keep(test_client, data):
    c = test_client
    keep = create(c, "create_customer", {"name": "Test Merge Keep Ltd", "town": "Pune"})[1]
    dup = create(c, "create_customer", {"name": "Test Merge Dup Ltd", "town": "Pune"})[1]
    with pytest.raises(Refused, match="same"):
        create(c, "merge_customers", {"keep": "Test Merge Keep Ltd", "merge_into_it": "Test Merge Keep Ltd"})
    create(c, "merge_customers", {"keep": "Test Merge Keep Ltd", "merge_into_it": "Test Merge Dup Ltd"})
    assert c.get(f"/thirdparties/{keep}")["name"] == "Test Merge Keep Ltd"
    assert not c.get("/thirdparties", sqlfilters="(t.rowid:=:" + str(dup) + ")")
    c.request("DELETE", f"/thirdparties/{keep}")
