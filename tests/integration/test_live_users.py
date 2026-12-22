"""The demo users against the demo instance (port 8081, database dolibarr_test): who gets which role, and what Dolibarr itself refuses. Read-only."""

import httpx
import pytest

from dolibarr_mcp.config import ROOT
from dolibarr_mcp.dolibarr import errors
from dolibarr_mcp.dolibarr.client import DolibarrClient
from dolibarr_mcp.dolibarr.mappers import document, product, third_party
from dolibarr_mcp.security.roles import load_role_map
from dolibarr_mcp.service import make_session

from ..conftest import URL

EXPECTED = {"demo_sales": ("sales",), "demo_warehouse": ("warehouse",), "demo_accountant": ("accountant",), "demo_admin": ("admin",), "demo_release": ("release_manager",)}


def client_for(passwords, user) -> DolibarrClient:
    key = httpx.post(URL + "/login", json={"login": user, "password": passwords[user]}, timeout=60).json()["success"]["token"]
    return DolibarrClient(key, base_url=URL)


@pytest.mark.parametrize("user", EXPECTED)
def test_every_demo_user_gets_the_expected_role(passwords, user):
    session = make_session(None, client_for(passwords, user), load_role_map(ROOT / "config" / "role_map.json"))
    assert tuple(session.roles) == EXPECTED[user]


def test_a_user_without_a_role_cannot_start_the_server(passwords):
    with pytest.raises(ValueError, match="no voice role"):
        make_session(None, client_for(passwords, "demo_norights"), load_role_map(ROOT / "config" / "role_map.json"))


def test_a_user_without_rights_gets_a_clean_refusal_from_dolibarr(passwords):
    with pytest.raises(errors.Forbidden) as e:
        client_for(passwords, "demo_norights").get("/orders", limit=1)
    assert str(e.value) == errors.Forbidden.user_message


def test_live_reads_through_the_mappers(passwords):
    client = client_for(passwords, "demo_sales")
    assert {t.name for t in map(third_party, client.get("/thirdparties", sqlfilters="(t.nom:like:'Sharma%')"))} >= {"Sharma Traders", "Sharma Trading Company"}
    assert product(client.get("/products", limit=1)[0]).ref
    assert document(client.get("/orders", limit=1)[0]).socid
    with pytest.raises(errors.Forbidden):
        client.get("/bankaccounts")  # sales has no bank right
