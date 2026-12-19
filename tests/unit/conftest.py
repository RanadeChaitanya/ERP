"""Fake Dolibarr and settings shared by the unit tests."""

import httpx
import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

KEY = "k3y-SECRETSECRETSECRET-0001"
PASSWORD = "Pa55-do-not-log-me!"
USER = {
    "id": "7",
    "login": "asha",
    "firstname": "Asha",
    "lastname": "Rao",
    "admin": "0",
    "pass_crypted": "$2y$hash",
    "salary": "90000",
    "rights": {"societe": {"lire": 1}, "commande": {"lire": 1, "creer": 1}},
    "user_group_list": [{"name": "voice-sales"}],
}


def fake_dolibarr(request: httpx.Request) -> httpx.Response:
    path = request.url.path.removeprefix("/api/index.php")
    if path == "/login":
        import json

        body = json.loads(request.content)
        ok = body == {"login": "asha", "password": PASSWORD}
        return httpx.Response(200, json={"success": {"token": KEY}}) if ok else httpx.Response(403, json={"error": {"message": "Access denied"}})
    if path == "/users/info":
        return httpx.Response(200, json=USER) if request.headers.get("DOLAPIKEY") == KEY else httpx.Response(401, json={})
    return httpx.Response(401 if "DOLAPIKEY" not in request.headers else 404, json={})


@pytest.fixture
def settings(tmp_path):
    return Settings(
        _env_file=None,
        key_encryption_secret=Fernet.generate_key().decode(),
        session_secret="s" * 48,
        key_store_path=tmp_path / "keys.db",
        audit_database_url=f"sqlite:///{tmp_path / 'audit.db'}",
        login_max_failures=3,
        login_rate_per_minute=50,
        dolibarr_base_url="http://dolibarr.test/api/index.php",
        allowed_origins=["https://panel.example"],
    )


@pytest.fixture
def app(settings):
    return create_app(settings, transport=httpx.MockTransport(fake_dolibarr))


@pytest.fixture
def web(app):
    with TestClient(app, base_url="https://testserver") as c:  # https: the session cookie is Secure
        yield c


@pytest.fixture
def signed_in(web):
    me = web.post("/login", json={"username": "asha", "password": PASSWORD}).json()
    web.headers["X-CSRF-Token"] = me["csrf_token"]
    return web
