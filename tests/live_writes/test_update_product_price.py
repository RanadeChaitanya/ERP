"""Live test of the update_product_price tool on the throwaway demo instance: preview, do it, check the record."""

from .common import create


def test_update_product_price(test_client, data):
    c, path = test_client, f"/products/{data['product_id']}"
    old = float(c.get(path)["price"])
    create(c, "update_product_price", {"product": data["product"], "price": old + 5})
    assert float(c.get(path)["price"]) == old + 5
    create(c, "update_product_price", {"product": data["product"], "price": old})
