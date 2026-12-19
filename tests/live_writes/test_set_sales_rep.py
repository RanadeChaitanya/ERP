"""Live test of the set_sales_rep tool on the throwaway demo instance: preview, do it, check the record."""

from .common import create


def test_make_me_the_sales_rep_of_a_customer(test_client, data):
    c = test_client
    cid = create(c, "create_customer", {"name": "Test Rep Customer"})[1]
    p, _ = create(c, "set_sales_rep", {"customer_name": "Test Rep Customer"})
    assert "sales representative" in p.preview
    assert c.get(f"/thirdparties/{cid}/representatives")
    c.request("DELETE", f"/thirdparties/{cid}")
