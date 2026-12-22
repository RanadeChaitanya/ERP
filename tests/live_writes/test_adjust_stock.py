"""Live test of the adjust_stock tool on the throwaway demo instance: preview, do it, check the record."""

import pytest

from dolibarr_mcp.handlers.writes import Refused

from .common import create


def stock(c, pid):
    return float(c.get(f"/products/{pid}")["stock_reel"] or 0)


def test_adjust_stock_up_and_back_down(test_client, data):
    c = test_client
    house = c.get("/warehouses", limit=1)[0]["label"]
    before = stock(c, data["product_id"])
    create(c, "adjust_stock", {"product": data["product"], "quantity": 5, "warehouse": house, "reason": "test count"})
    assert stock(c, data["product_id"]) == before + 5
    create(c, "adjust_stock", {"product": data["product"], "quantity": -5, "warehouse": house, "reason": "test count back"})
    assert stock(c, data["product_id"]) == before
    with pytest.raises(Refused, match="only"):
        create(c, "adjust_stock", {"product": data["product"], "quantity": -(before + 1), "warehouse": house})
