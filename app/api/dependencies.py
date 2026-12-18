"""What a route needs: the service wiring, the current session and the CSRF check."""

from __future__ import annotations

import hmac
from dataclasses import dataclass

import httpx
from fastapi import Request

from ..config import Settings
from ..dolibarr.client import DolibarrClient
from ..orchestrator.orchestrator import Orchestrator
from ..security.auth import Authenticator, LoginGuard
from ..security.keys import KeyStore
from ..security.sessions import Session, SessionManager
from .errors import ApiError

COOKIE = "voice_session"


@dataclass
class Services:
    settings: Settings
    http: httpx.Client
    sessions: SessionManager
    keys: KeyStore
    guard: LoginGuard
    authenticator: Authenticator
    role_map: dict
    orchestrator: Orchestrator
    speech: object = None  # app.speech.engine.LocalSpeech, made on first use

    def client(self, api_key: str | None) -> DolibarrClient:
        return DolibarrClient(api_key, base_url=str(self.settings.dolibarr_base_url), http=self.http, retries=self.settings.dolibarr_read_retries)


def services(request: Request) -> Services:
    return request.app.state.services


def local_speech(sv: Services):
    if sv.speech is None:
        from ..speech.engine import LocalSpeech

        sv.speech = LocalSpeech(sv.settings)
    return sv.speech


def current_session(request: Request) -> Session:
    session = services(request).sessions.resolve(request.cookies.get(COOKIE))
    if session is None:
        raise ApiError(401, "not_signed_in", "Please sign in.")
    return session


def csrf_session(request: Request) -> Session:
    """For every state-changing request: a valid session AND the token only our own page could have read."""
    session = current_session(request)
    if not hmac.compare_digest(request.headers.get("X-CSRF-Token", "").encode(), session.csrf.encode()):
        raise ApiError(403, "csrf", "Your page is out of date. Reload it and try again.")
    return session
