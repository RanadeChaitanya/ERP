"""Live test of the set_delivery_date tool on the throwaway demo instance: preview, do it, check the record."""

from datetime import datetime

from .common import create, delete_order, draft_order


def test_set_the_delivery_date_of_an_order(test_client, data):
    c = test_client
    _, oid = draft_order(c, data)
    create(c, "set_delivery_date", {"order_reference": c.get(f"/orders/{oid}")["ref"], "date": "2027-06-15"})
    got = c.get(f"/orders/{oid}")["delivery_date"]
    assert datetime.fromtimestamp(int(got)).date().isoformat() == "2027-06-15"
    delete_order(c, oid)
