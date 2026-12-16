"""Thin REST client. Always acts as ONE user: the key passed in. The service never holds an admin key."""

from __future__ import annotations

import logging
import time

import httpx

from .. import config
from .errors import DolibarrError, Timeout, error_for

log = logging.getLogger("dolibarr")
RETRY_STATUS = {502, 503, 504}

__all__ = ["DolibarrClient", "DolibarrError", "shared_http"]


def shared_http(timeout: float = 30, transport: httpx.BaseTransport | None = None) -> httpx.Client:
    """One connection pool for the whole service. It carries no key: each request adds its own user's header."""
    return httpx.Client(timeout=timeout, transport=transport, headers={"Accept": "application/json"})


class DolibarrClient:
    def __init__(
        self,
        api_key: str | None,
        base_url: str | None = None,
        transport: httpx.BaseTransport | None = None,
        timeout: float = 60,
        http: httpx.Client | None = None,
        retries: int = 2,
        backoff: float = 0.25,
    ):
        self._owns_http = http is None
        self._http = http or shared_http(timeout, transport)
        self._base = (base_url or config.DOLIBARR_BASE_URL).rstrip("/")
        self._headers = {"DOLAPIKEY": api_key} if api_key else {}
        self._retries, self._backoff = retries, backoff

    def __repr__(self) -> str:  # a repr must never show the key
        return f"DolibarrClient({self._base})"

    @property
    def base_url(self) -> str:
        return self._base

    def _send(self, method: str, path: str, **kw) -> httpx.Response:
        """Only GET is retried: repeating a write whose outcome is unknown could create a second record."""
        attempts = 1 + (self._retries if method == "GET" else 0)
        for attempt in range(attempts):
            last = attempt == attempts - 1
            try:
                r = self._http.request(method, self._base + path, headers=self._headers, **kw)
            except httpx.TimeoutException as e:
                if last:
                    log.warning("dolibarr timeout", extra={"fields": {"method": method, "path": path}})
                    raise Timeout() from e
            except httpx.TransportError as e:
                if last:
                    log.warning("dolibarr unreachable", extra={"fields": {"method": method, "path": path, "error": type(e).__name__}})
                    raise DolibarrError() from e
            else:
                if r.status_code not in RETRY_STATUS or last:
                    return r
            time.sleep(self._backoff * 2**attempt)
        raise AssertionError("unreachable")

    def _fail(self, method: str, path: str, r: httpx.Response) -> DolibarrError:
        log.warning("dolibarr error", extra={"fields": {"method": method, "path": path, "status": r.status_code, "body": r.text[:300]}})
        return error_for(r.status_code)

    def get(self, path: str, **params):
        """GET. Dolibarr answers 404 when a search matches nothing: that is returned as None, every other failure raises."""
        r = self._send("GET", path, params={k: v for k, v in params.items() if v is not None})
        if r.status_code == 404:
            return None
        if r.status_code >= 400:
            raise self._fail("GET", path, r)
        return r.json()

    def request(self, method: str, path: str, json=None):
        r = self._send(method, path, json=json)
        if r.status_code >= 400:
            raise self._fail(method, path, r)
        return r.json() if r.content else None

    def close(self) -> None:
        if self._owns_http:
            self._http.close()
