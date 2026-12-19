"""Live test of the add_customer_discount tool on the throwaway demo instance: preview, do it, check the record."""

from .common import create


def test_give_a_customer_a_discount_credit(test_client, data):
    c = test_client
    cid = create(c, "create_customer", {"name": "Test Discount Customer"})[1]
    create(c, "add_customer_discount", {"customer_name": "Test Discount Customer", "amount": 100, "reason": "test goodwill"})
    got = c.get(f"/thirdparties/{cid}/fixedamountdiscounts")
    assert got and float(got[0]["amount_ht"]) == 100.0
    c.request("DELETE", f"/thirdparties/{cid}")
