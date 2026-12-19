"""Live test of the close_quote tool on the throwaway demo instance: preview, do it, check the record."""

from .common import create


def quote(c, data):
    _, out = create(c, "create_draft_quote", {"customer_name": data["customer"], "lines": [{"product": data["product"], "quantity": 2}]})
    return out, c.get(f"/proposals/{out}")["ref"]


def test_close_quote(test_client, data):
    c = test_client
    for outcome, status in (("accepted", 2), ("declined", 3)):
        qid, ref = quote(c, data)
        create(c, "validate_quote", {"quote_reference": ref})
        create(c, "close_quote", {"quote_reference": c.get(f"/proposals/{qid}")["ref"], "outcome": outcome})
        assert int(c.get(f"/proposals/{qid}")["statut"]) == status
