"""Live test of the create_warehouse tool on the throwaway demo instance: preview, do it, check the record."""

from .common import create


def test_create_and_rename_a_warehouse(test_client, data):
    c = test_client
    wid = create(c, "create_warehouse", {"name": "Test Depot"})[1]
    assert c.get(f"/warehouses/{wid}")["label"] == "Test Depot"
    create(c, "update_warehouse", {"warehouse": "Test Depot", "new_name": "Test Depot 2", "description": "scratch"})
    assert c.get(f"/warehouses/{wid}")["label"] == "Test Depot 2"
    c.request("DELETE", f"/warehouses/{wid}")
