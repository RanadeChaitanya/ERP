"""Live write tests. Throwaway instance ONLY (port 8081, database dolibarr_test). Reset it with scripts/reset_demo.py."""

import pytest


@pytest.fixture(scope="session")
def data(test_client):
    """A few real records of the throwaway database to write against."""
    c = test_client
    assert c.base_url.startswith("http://127.0.0.1:8081"), "write tests must never touch the real instance"
    cust = c.get("/thirdparties/15")
    product = c.get("/products", sqlfilters="(t.ref:=:'MIS-ABR-002')")[0]
    supplier = c.get("/thirdparties/3")
    project = c.get("/projects", limit=1)[0]
    bank = c.get("/bankaccounts", limit=1)[0]
    return {
        "customer": cust["name"],
        "customer_id": str(cust["id"]),
        "product": product["ref"],
        "product_id": str(product["id"]),
        "supplier": supplier["name"],
        "project": project["ref"],
        "bank": bank["label"],
    }
