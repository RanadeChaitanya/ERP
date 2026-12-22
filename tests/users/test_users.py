"""Looking up colleagues returns only what is needed."""

import httpx

from dolibarr_mcp.dolibarr.client import DolibarrClient
from dolibarr_mcp.registry.map.classify import blocked_reason
from dolibarr_mcp.registry.registry import load_registry
from dolibarr_mcp.resolver.users import ALLOWED, REQUEST_FIELDS, find_user

FULL = {
    "id": "2",
    "firstname": "Arjun",
    "lastname": "Deshmukh",
    "statut": "1",
    "login": "adeshmukh",
    "pass_crypted": "$2y$secret",
    "email": "a@x.example",
    "salary": "90000",
    "iplastlogin": "10.0.0.5",
    "api_key": "KEY",
    "address": "12 Road",
    "personal_mobile": "999",
    "admin": "0",
}


def test_only_id_and_display_name_leave_the_handler_even_if_dolibarr_returns_everything():
    seen = []

    def h(req):
        seen.append(dict(req.url.params))
        return httpx.Response(200, json=[FULL])

    out = find_user(DolibarrClient("k", "http://x/api/index.php", transport=httpx.MockTransport(h)), "Arjun")
    assert out == [{"id": "2", "display_name": "Arjun Deshmukh"}]
    assert set(out[0]) == set(ALLOWED)
    assert "pass_crypted" not in str(out) and "salary" not in str(out) and "KEY" not in str(out)
    assert seen[0]["properties"] == REQUEST_FIELDS  # the request itself already asks for the minimum


def test_inactive_users_are_dropped():
    t = httpx.MockTransport(lambda r: httpx.Response(200, json=[{**FULL, "statut": "0"}]))
    assert find_user(DolibarrClient("k", "http://x/api/index.php", transport=t), "Arjun") == []


def test_no_tool_touches_users_and_every_users_operation_is_blocked():
    import json

    from dolibarr_mcp.registry.map.generate import SPEC

    for t in load_registry().list():
        for e in [t.code.dolibarr_endpoint, *t.code.supporting_endpoints]:
            assert not e.path.startswith("/users"), t.name
    for p, v in json.loads(SPEC.read_text(encoding="utf-8"))["paths"].items():
        if p.startswith("/users"):
            for m in v:
                if m in ("get", "post", "put", "delete"):
                    assert blocked_reason(m.upper(), p), (m, p)


def test_live_endpoint_really_returns_sensitive_fields_so_the_filter_is_needed(test_client):
    row = test_client.get("/users", limit=1)[0]
    assert "pass_crypted" in row and "salary" in row  # evidence for why the handler filters
    out = find_user(test_client, "Deshmukh")
    assert out and set(out[0]) == {"id", "display_name"}


def test_own_user_id_lookup_keeps_nothing_but_the_id():
    from dolibarr_mcp.resolver.users import current_user_id

    t = httpx.MockTransport(lambda r: httpx.Response(200, json=FULL))
    assert current_user_id(DolibarrClient("k", "http://x/api/index.php", transport=t)) == 2
