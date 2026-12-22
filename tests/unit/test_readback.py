"""After a change, the record is read back and compared before saying it happened."""

import pytest

from dolibarr_mcp.handlers.writes import Prepared, Refused, commit


class Erp:
    def request(self, method, path, body=None):
        return 7


def test_a_change_that_cannot_be_read_back_is_reported_not_called_done():
    bad = Prepared("create_warehouse", "x", "POST", "/warehouses", check=lambda c, out: False)
    with pytest.raises(Refused, match="did not save"):
        commit(Erp(), bad)
    assert commit(Erp(), Prepared("create_warehouse", "x", "POST", "/warehouses", check=lambda c, out: out == 7)) == 7
