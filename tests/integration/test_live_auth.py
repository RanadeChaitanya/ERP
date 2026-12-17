"""Against the demo instance (port 8081, database dolibarr_test) with the real demo users. Read-only."""

import json
import socket
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.config import Settings
from app.dolibarr import errors
from app.dolibarr.mappers import document, product, third_party
from app.main import create_app

URL = "http://127.0.0.1:8081/api/index.php"
FILE = Path("D:/ERP/secrets/demo-users.txt")


@pytest.fixture(scope="module")
def passwords():
    try:
        socket.create_connection(("127.0.0.1", 8081), timeout=2).close()
    except OSError:
        pytest.skip("demo instance (port 8081) is not running")
    return json.loads(FILE.read_text(encoding="utf-8"))


@pytest.fixture
def app(tmp_path, passwords):
    return create_app(
        Settings(
            _env_file=None,
            key_encryption_secret=Fernet.generate_key().decode(),
            session_secret="s" * 48,
            key_store_path=tmp_path / "k.db",
            audit_database_url=f"sqlite:///{tmp_path / 'audit.db'}",
            dolibarr_base_url=URL,
            login_max_failures=3,
        )
    )


def login(app, user, password):
    c = TestClient(app, base_url="https://testserver")
    return c, c.post("/login", json={"username": user, "password": password})


EXPECTED = {
    "demo_sales": ["sales"],
    "demo_warehouse": ["warehouse"],
    "demo_accountant": ["accountant"],
    "demo_admin": ["admin"],
    "demo_release": ["release_manager"],
    "demo_norights": [],
}


@pytest.mark.parametrize("user", EXPECTED)
def test_every_demo_user_can_log_in_with_the_expected_voice_role(app, passwords, user):
    _, r = login(app, user, passwords[user])
    assert r.status_code == 200, r.text
    assert r.json()["roles"] == EXPECTED[user]
    stored = app.state.services.keys.get(r.json()["user_id"])
    assert stored and stored not in r.text


def test_wrong_password_and_lockout(app, passwords):
    for _ in range(3):
        assert login(app, "demo_sales", "wrong")[1].status_code == 401
    assert login(app, "demo_sales", passwords["demo_sales"])[1].status_code == 429


def test_a_user_without_rights_gets_a_clean_refusal_from_dolibarr(app, passwords):
    _, r = login(app, "demo_norights", passwords["demo_norights"])
    sv = app.state.services
    client = sv.client(sv.keys.get(r.json()["user_id"]))
    with pytest.raises(errors.Forbidden) as e:
        client.get("/orders", limit=1)
    assert str(e.value) == errors.Forbidden.user_message


def test_live_reads_through_the_mappers(app, passwords):
    _, r = login(app, "demo_sales", passwords["demo_sales"])
    sv = app.state.services
    client = sv.client(sv.keys.get(r.json()["user_id"]))
    assert {t.name for t in map(third_party, client.get("/thirdparties", sqlfilters="(t.nom:like:'Sharma%')"))} == {"Sharma Traders", "Sharma Trading Company"}
    assert product(client.get("/products", limit=1)[0]).ref
    assert document(client.get("/orders", limit=1)[0]).socid
    with pytest.raises(errors.Forbidden):
        client.get("/bankaccounts")  # sales has no bank right


def test_health_against_the_real_instance(app):
    with TestClient(app) as c:
        assert c.get("/health").json() == {"status": "ok", "dolibarr": "reachable"}
