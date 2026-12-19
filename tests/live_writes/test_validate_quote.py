"""Live test of the validate_quote tool on the throwaway demo instance: preview, do it, check the record."""

from .common import create


def quote(c, data):
    _, out = create(c, "create_draft_quote", {"customer_name": data["customer"], "lines": [{"product": data["product"], "quantity": 2}]})
    return out, c.get(f"/proposals/{out}")["ref"]


def test_validate_quote(test_client, data):
    c = test_client
    qid, ref = quote(c, data)
    create(c, "validate_quote", {"quote_reference": ref})
    r = c.get(f"/proposals/{qid}")
    assert int(r["statut"]) == 1 and r["ref"] != ref
