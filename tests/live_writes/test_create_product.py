"""Live test of the create_product tool on the throwaway demo instance: preview, do it, check the record."""

import time

from .common import create


def test_create_product(test_client):
    name = f"Voice Widget {int(time.time())}"
    _, pid = create(test_client, "create_product", {"name": name, "price": 1500, "tax_percent": 18})
    saved = test_client.get(f"/products/{pid}")
    assert saved["label"] == name and float(saved["price"]) == 1500
    test_client.request("DELETE", f"/products/{pid}")
