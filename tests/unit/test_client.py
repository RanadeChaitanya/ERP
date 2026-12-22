"""The Dolibarr client: errors, retries for reads only, and the per-person key."""

import httpx
import pytest

from dolibarr_mcp.dolibarr import errors
from dolibarr_mcp.dolibarr.client import DolibarrClient


def client(handler, **kw):
    return DolibarrClient("secret-key", base_url="http://d/api", http=httpx.Client(transport=httpx.MockTransport(handler)), backoff=0, **kw)


@pytest.mark.parametrize(
    "status,kind", [(400, errors.ValidationFailed), (401, errors.Unauthorized), (403, errors.Forbidden), (404, errors.NotFound), (409, errors.Conflict), (500, errors.ServerError)]
)
def test_each_status_becomes_its_own_error_without_the_upstream_body(status, kind, caplog):
    c = client(lambda r: httpx.Response(status, text="SQL error near llx_user token=abc123 asha@example.com"))
    with pytest.raises(kind) as e:
        c.request("POST", "/orders", {})
    assert "llx_user" not in str(e.value) and e.value.status == status


def test_a_timeout_is_typed_and_reads_are_retried_but_writes_never():
    calls = []

    def slow(r):
        calls.append(r.method)
        raise httpx.ReadTimeout("slow", request=r)

    c = client(slow, retries=2)
    with pytest.raises(errors.Timeout):
        c.get("/orders")
    with pytest.raises(errors.Timeout):
        c.request("POST", "/orders", {})
    assert calls == ["GET", "GET", "GET", "POST"]


def test_a_gateway_error_on_a_read_is_retried_and_can_succeed():
    answers = [httpx.Response(503), httpx.Response(200, json=[1])]
    assert client(lambda r: answers.pop(0)).get("/orders") == [1]


def test_search_404_is_no_rows_and_the_key_is_per_client_and_hidden():
    seen = []

    def h(r):
        seen.append(r.headers["DOLAPIKEY"])
        return httpx.Response(404)

    shared = httpx.Client(transport=httpx.MockTransport(h))
    a, b = DolibarrClient("key-a", base_url="http://d", http=shared), DolibarrClient("key-b", base_url="http://d", http=shared)
    assert a.get("/x") is None and b.get("/x") is None
    assert seen == ["key-a", "key-b"] and "key-a" not in repr(a)
    assert "DOLAPIKEY" not in shared.headers
