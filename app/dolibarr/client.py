"""Thin REST client. Always acts as ONE user: the key passed in. The service never holds an admin key."""
from __future__ import annotations

import httpx

from .. import config


class DolibarrError(Exception):
    def __init__(self, status: int, message: str):
        super().__init__(f"Dolibarr answered {status}: {message}")
        self.status = status


class DolibarrClient:
    def __init__(self, api_key: str, base_url: str | None = None, transport: httpx.BaseTransport | None = None, timeout: float = 60):
        self._http = httpx.Client(base_url=(base_url or config.DOLIBARR_BASE_URL).rstrip("/"), headers={"DOLAPIKEY": api_key, "Accept": "application/json"},
                                  timeout=timeout, transport=transport)

    def get(self, path: str, **params):
        """GET. Dolibarr answers 404 when a search matches nothing: that is returned as None, every other failure raises."""
        r = self._http.get(path, params={k: v for k, v in params.items() if v is not None})
        if r.status_code == 404:
            return None
        if r.status_code >= 400:
            raise DolibarrError(r.status_code, r.text[:200])
        return r.json()

    def request(self, method: str, path: str, json=None):
        r = self._http.request(method, path, json=json)
        if r.status_code >= 400:
            raise DolibarrError(r.status_code, r.text[:200])
        return r.json() if r.content else None

    def close(self) -> None:
        self._http.close()
