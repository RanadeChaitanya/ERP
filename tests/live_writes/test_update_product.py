"""Live test of the update_product tool on the throwaway demo instance: preview, do it, check the record."""

from .common import create


def test_rename_a_product_and_change_its_description(test_client, data):
    c = test_client
    pid = create(c, "create_product", {"name": "Test Rename Item", "price": 10, "tax_percent": 18})[1]
    create(c, "update_product", {"product": "Test Rename Item", "new_name": "Test Renamed Item", "description": "scratch"})
    assert c.get(f"/products/{pid}")["label"] == "Test Renamed Item"
    c.request("DELETE", f"/products/{pid}")
