"""Live test of the transfer_between_accounts tool on the throwaway demo instance: preview, do it, check the record."""

import pytest

from dolibarr_mcp.handlers.writes import Refused

from .common import create


def test_transfer_money_between_two_accounts(test_client, data):
    c = test_client
    other = create(c, "create_bank_account", {"name": "Test Transfer Target"})[1]
    p, out = create(c, "transfer_between_accounts", {"from_account": data["bank"], "to_account": "Test Transfer Target", "amount": 123.0, "description": "test transfer"})
    assert "bank_id_to" in out and p.value == 123.0
    lines = c.get(f"/bankaccounts/{other}/lines") or []
    assert any(abs(float(x["amount"]) - 123.0) < 0.01 for x in lines)
    for x in lines:
        c.request("DELETE", f"/bankaccounts/{other}/lines/{x['id']}")
    for x in c.get("/bankaccounts/1/lines", sortfield="rowid", sortorder="DESC", limit=5) or []:
        if x.get("label") == "test transfer":
            c.request("DELETE", f"/bankaccounts/1/lines/{x['id']}")
    c.request("DELETE", f"/bankaccounts/{other}")
    with pytest.raises(Refused, match="same"):
        create(c, "transfer_between_accounts", {"from_account": data["bank"], "to_account": data["bank"], "amount": 5})
