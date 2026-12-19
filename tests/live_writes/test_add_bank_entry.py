"""Live test of the add_bank_entry tool on the throwaway demo instance: preview, do it, check the record."""

from .common import create


def test_add_and_delete_a_bank_entry(test_client, data):
    c = test_client
    bid = create(c, "create_bank_account", {"name": "Test Entries"})[1]
    create(c, "add_bank_entry", {"account": "Test Entries", "amount": -250.0, "label": "test bank fee"})
    line = next(x for x in c.get(f"/bankaccounts/{bid}/lines") if x["label"] == "test bank fee")
    assert float(line["amount"]) == -250.0
    create(c, "remove_bank_entry", {"account": "Test Entries", "label": "bank fee"})
    assert not any(x["label"] == "test bank fee" for x in c.get(f"/bankaccounts/{bid}/lines") or [])
    c.request("DELETE", f"/bankaccounts/{bid}")
