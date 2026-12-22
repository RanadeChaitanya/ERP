"""What people say for a payment method maps to the right Dolibarr payment type."""

import json

import pytest

from dolibarr_mcp.registry.payments import PaymentConfigError, load_map, resolve_method, verify_at_startup
from dolibarr_mcp.registry.registry import load_registry


class Dict:
    def __init__(self, rows):
        self.rows = rows

    def get(self, path, **kw):
        assert path == "/setup/dictionary/payment_types"
        return self.rows


GOOD = [{"id": "2", "code": "VIR"}, {"id": "7", "code": "CHQ"}, {"id": "4", "code": "LIQ"}, {"id": "6", "code": "CB"}]


def test_map_loads_and_matches_the_tool_enum():
    enum = set(load_registry().get("record_payment").model_view.arguments["properties"]["payment_method"]["enum"])
    assert enum == set(load_map())


def test_startup_check_passes_when_every_id_exists_with_the_same_code():
    verify_at_startup(Dict(GOOD))


def test_startup_check_fails_clearly_for_a_missing_id():
    with pytest.raises(PaymentConfigError, match="'cash': id 4 is not an active payment type"):
        verify_at_startup(Dict([r for r in GOOD if r["id"] != "4"]))


def test_startup_check_fails_clearly_for_a_wrong_code():
    bad = [{"id": "2", "code": "XXX"}] + GOOD[1:]
    with pytest.raises(PaymentConfigError, match="id 2 is XXX in Dolibarr, but the map says VIR"):
        verify_at_startup(Dict(bad))


def test_bad_config_file_is_a_clear_error(tmp_path):
    f = tmp_path / "m.json"
    f.write_text(json.dumps({"cash": {"id": "four"}}))
    with pytest.raises(PaymentConfigError, match="needs an integer 'id'"):
        load_map(f)
    with pytest.raises(PaymentConfigError, match="Cannot read"):
        load_map(tmp_path / "missing.json")


@pytest.mark.parametrize(
    "said,method", [("bank transfer", "bank transfer"), ("NEFT", "bank transfer"), ("Cheque", "cheque"), ("check", "cheque"), ("cash", "cash"), ("credit card", "card")]
)
def test_known_methods_and_aliases(said, method):
    c = resolve_method(said)
    assert c.status == "ok" and c.method == method and isinstance(c.payment_id, int)


@pytest.mark.parametrize("said", ["bitcoin", "barter", "", "upi qr"])
def test_an_unknown_method_makes_the_assistant_ask(said):
    c = resolve_method(said)
    assert c.status == "ask" and c.payment_id is None and "cheque" in c.question


def test_live_dictionary_matches_the_shipped_map(test_client):
    verify_at_startup(test_client)
