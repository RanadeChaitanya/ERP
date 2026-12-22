"""Live test of the create_bank_account tool on the throwaway demo instance: preview, do it, check the record."""

import pytest

from dolibarr_mcp.handlers.writes import Refused

from .common import create


def test_create_a_bank_account_and_refuse_a_duplicate(test_client, data):
    c = test_client
    bid = create(c, "create_bank_account", {"name": "Test Savings"})[1]
    assert c.get(f"/bankaccounts/{bid}")["label"] == "Test Savings"
    with pytest.raises(Refused, match="already"):
        create(c, "create_bank_account", {"name": "Test Savings"})
    c.request("DELETE", f"/bankaccounts/{bid}")
