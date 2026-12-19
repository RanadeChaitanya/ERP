"""Sign-in, lockout, sessions, request limits, and that no key reaches a log."""

import io
import json
import logging
from datetime import UTC, datetime, timedelta

from app.observability.logs import JsonFormatter
from app.security.sessions import SessionManager

from .conftest import KEY, PASSWORD


def test_login_sets_a_locked_down_cookie_and_returns_no_key(web):
    r = web.post("/login", json={"username": "asha", "password": PASSWORD})
    assert r.status_code == 200 and r.json()["roles"] == ["sales"]
    cookie = r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "secure" in cookie and "samesite=strict" in cookie
    assert KEY not in r.text and PASSWORD not in r.text
    assert web.app.state.services.keys.get("7") == KEY


def test_wrong_password_is_refused_then_locked_out(web):
    for _ in range(3):
        r = web.post("/login", json={"username": "asha", "password": "nope"})
        assert r.status_code == 401 and r.json()["code"] == "login_failed" and r.json()["trace_id"]
    r = web.post("/login", json={"username": "asha", "password": PASSWORD})  # right password, still locked
    assert r.status_code == 429 and r.json()["code"] == "locked"


def test_login_rate_limit_per_address(settings):
    import httpx
    from fastapi.testclient import TestClient

    from app.main import create_app

    from .conftest import fake_dolibarr

    app = create_app(settings.model_copy(update={"login_rate_per_minute": 2}), transport=httpx.MockTransport(fake_dolibarr))
    with TestClient(app, base_url="https://testserver") as c:
        codes = [c.post("/login", json={"username": f"u{i}", "password": "x"}).status_code for i in range(3)]
    assert codes == [401, 401, 429]


def test_routes_need_a_session_and_writes_need_csrf(web, signed_in):
    assert signed_in.get("/me").json()["login"] == "asha"
    del signed_in.headers["X-CSRF-Token"]
    assert signed_in.post("/command", json={"text": "hi"}).json()["code"] == "csrf"
    signed_in.cookies.clear()
    assert signed_in.get("/me").status_code == 401


def test_logout_revokes_the_session_even_if_the_cookie_is_replayed(signed_in):
    token = signed_in.cookies.get("voice_session")
    assert signed_in.post("/logout").status_code == 204
    signed_in.cookies.set("voice_session", token)
    assert signed_in.get("/me").status_code == 401


def test_sessions_expire_and_tampering_is_refused():
    now = [datetime(2026, 12, 16, tzinfo=UTC)]
    m = SessionManager("s" * 48, 30, clock=lambda: now[0])
    token, _ = m.create(user_id="1", login="a", display_name="A", roles=(), rights=frozenset())
    assert m.resolve(token) and not m.resolve(token + "0") and not m.resolve("x.y") and not m.resolve(None) and not m.resolve("é.é")
    now[0] += timedelta(minutes=31)
    assert m.resolve(token) is None


def test_foreign_origin_is_refused_and_cors_only_allows_the_configured_one(web):
    r = web.post("/login", json={"username": "asha", "password": PASSWORD}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403 and r.json()["code"] == "bad_origin"
    pre = web.options("/command", headers={"Origin": "https://panel.example", "Access-Control-Request-Method": "POST"})
    assert pre.headers["access-control-allow-origin"] == "https://panel.example"
    bad = web.options("/command", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert "access-control-allow-origin" not in bad.headers


def test_health_has_no_secrets(web):
    r = web.get("/health")
    assert r.json() == {"status": "ok", "dolibarr": "reachable"} and r.headers["X-Trace-Id"]


def test_input_limits_and_error_shape(signed_in):
    long = signed_in.post("/command", json={"text": "x" * 4001})
    assert long.status_code == 422 and long.json()["code"] == "utterance_too_long"
    huge = signed_in.post("/command", json={"text": "x" * 9000})
    assert huge.status_code == 422 and "xxxx" not in huge.text
    extra = signed_in.post("/command", json={"text": "hi", "admin": True})
    assert extra.status_code == 422
    for path, body in (("/command", {"text": "hi"}), ("/confirm", {"token": "t"}), ("/cancel", {"token": "t"})):
        assert signed_in.post(path, json=body).status_code == 501
    assert set(signed_in.get("/nothing").json()) == {"code", "message", "trace_id"}


def test_a_user_cannot_file_someone_elses_key(signed_in):
    assert signed_in.post("/me/key", json={"api_key": KEY}).status_code == 204
    assert signed_in.post("/me/key", json={"api_key": "another-users-key-000"}).status_code == 401


def test_no_password_or_key_in_any_log_line(web):
    out = io.StringIO()
    handler = logging.StreamHandler(out)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.addHandler(handler)
    root.setLevel(logging.DEBUG)
    try:
        web.post("/login", json={"username": "asha", "password": PASSWORD})
        web.post("/login", json={"username": "asha", "password": "wrong-" + PASSWORD})
        web.post("/login", json={"username": "asha", "password": PASSWORD, "extra": KEY})
        me = web.get("/me").json()
        web.post("/me/key", json={"api_key": "bad-" + KEY}, headers={"X-CSRF-Token": me["csrf_token"]})
        logging.getLogger("x").error("upstream said api_key=%s password: %s", KEY, PASSWORD, extra={"fields": {"DOLAPIKEY": KEY, "note": "token=" + KEY}})
    finally:
        root.removeHandler(handler)
    logged = out.getvalue()
    assert KEY not in logged and PASSWORD not in logged
    assert all(json.loads(line)["trace_id"] for line in logged.splitlines())
