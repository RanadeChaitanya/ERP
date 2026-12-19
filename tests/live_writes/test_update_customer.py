"""Live test of the update_customer tool on the throwaway demo instance: preview, do it, check the record."""

from .common import create


def test_update_customer(test_client, data):
    c, path = test_client, f"/thirdparties/{data['customer_id']}"
    old = c.get(path).get("phone") or ""
    create(c, "update_customer", {"customer_name": data["customer"], "phone": "9811111111"})
    assert c.get(path)["phone"] == "9811111111"
    c.request("PUT", path, {"phone": old})
