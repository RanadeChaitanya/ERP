"""Live test of the update_contact tool on the throwaway demo instance: preview, do it, check the record."""

import time

from .common import create


def test_update_contact(test_client, data):
    c = test_client
    last = f"Zed{int(time.time())}"
    _, cid = create(c, "create_contact", {"customer_name": data["customer"], "last_name": last})
    create(c, "update_contact", {"contact_name": last, "phone": "9822222222"})
    assert c.get(f"/contacts/{cid}")["phone_pro"] == "9822222222"
    c.request("DELETE", f"/contacts/{cid}")
