"""Live test of the remove_bank_entry tool on the throwaway demo instance: preview, do it, check the record."""

import pytest

from dolibarr_mcp.handlers.writes import NeedsAnswer, prepare


def test_remove_bank_entry_asks_when_nothing_matches(test_client, data):
    with pytest.raises(NeedsAnswer):
        prepare(test_client, "remove_bank_entry", {"account": data["bank"], "label": "no such entry xyz"})
