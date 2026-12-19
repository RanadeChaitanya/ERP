"""Live test of the create_customer tool on the throwaway demo instance: preview, do it, check the record."""

import time

from .common import create


def test_create_customer(test_client):
    name = f"Voice Test {int(time.time())}"
    _, cid = create(test_client, "create_customer", {"name": name, "town": "Pune"})
    assert test_client.get(f"/thirdparties/{cid}")["name"] == name
    test_client.request("DELETE", f"/thirdparties/{cid}")
