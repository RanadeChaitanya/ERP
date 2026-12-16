"""The Phase A API. /command, /confirm and /cancel check everything they can and then say they are not built yet."""

from __future__ import annotations

import logging
from dataclasses import asdict

import httpx
from fastapi import APIRouter, Depends, Request, Response

from ..observability.tracing import trace_id
from ..security.auth import AuthFailed, identity_for
from ..security.roles import voice_roles
from ..security.sessions import Session
from .dependencies import COOKIE, Services, csrf_session, current_session, services
from .errors import ApiError
from .schemas import CancelRequest, CommandRequest, CommandResponse, ConfirmRequest, Health, KeyRequest, LoginRequest, Me

log = logging.getLogger("api")
router = APIRouter()


def _me(s: Session) -> Me:
    return Me(user_id=s.user_id, login=s.login, display_name=s.display_name, roles=list(s.roles), csrf_token=s.csrf, expires_at=s.expires_at)


@router.post("/login", response_model=Me)
def login(body: LoginRequest, request: Request, response: Response, sv: Services = Depends(services)) -> Me:
    address = request.client.host if request.client else "unknown"
    blocked = sv.guard.check(body.username, address)
    if blocked:
        raise ApiError(429, blocked, "Too many sign-in attempts. Wait a while and try again.")
    try:
        principal = sv.authenticator.authenticate(body.username, body.password.get_secret_value())
    except AuthFailed:
        sv.guard.failed(body.username)
        log.info("login refused", extra={"fields": {"username": body.username}})
        raise ApiError(401, "login_failed", "Wrong username or password.") from None
    sv.guard.succeeded(body.username)
    who = principal.identity
    sv.keys.put(who.user_id, principal.api_key)
    token, session = sv.sessions.create(user_id=who.user_id, login=who.login, display_name=who.display_name, roles=voice_roles(who, sv.role_map), rights=who.rights)
    response.set_cookie(COOKIE, token, httponly=True, secure=sv.settings.cookie_secure, samesite="strict", max_age=sv.settings.session_ttl_minutes * 60, path="/")
    log.info("login", extra={"fields": {"user_id": who.user_id, "roles": session.roles}})
    return _me(session)


@router.post("/logout", status_code=204)
def logout(response: Response, session: Session = Depends(csrf_session), sv: Services = Depends(services)) -> None:
    sv.orchestrator.conversations.forget(session.session_id)
    sv.sessions.revoke(session)
    response.delete_cookie(COOKIE, path="/")


@router.get("/health", response_model=Health)
def health(sv: Services = Depends(services)) -> Health:
    try:  # without a key Dolibarr refuses, which still proves it is answering
        sv.http.get(str(sv.settings.dolibarr_base_url).rstrip("/") + "/status", timeout=10)
        reachable = "reachable"
    except httpx.HTTPError as e:
        log.warning("health check failed", extra={"fields": {"error": type(e).__name__}})
        reachable = "unreachable"
    return Health(status="ok", dolibarr=reachable)


@router.get("/me", response_model=Me)
def me(session: Session = Depends(current_session)) -> Me:
    return _me(session)


@router.post("/me/key", status_code=204)
def set_key(body: KeyRequest, session: Session = Depends(csrf_session), sv: Services = Depends(services)) -> None:
    """A user supplies their own key (needed once sign-on stops handing us one). It must belong to them."""
    key = body.api_key.get_secret_value()
    owner = identity_for(sv.client(key))
    if owner.user_id != session.user_id:
        raise ApiError(403, "not_your_key", "That key belongs to a different user.")
    sv.keys.put(session.user_id, key)


def _not_built(phase: str) -> ApiError:
    return ApiError(501, "not_available", f"Voice commands are not available yet ({phase}). Use the normal Dolibarr screen.")


@router.post("/command", response_model=CommandResponse)
def command(body: CommandRequest, session: Session = Depends(csrf_session), sv: Services = Depends(services)) -> CommandResponse:
    if len(body.text) > sv.settings.max_utterance_chars:
        raise ApiError(422, "utterance_too_long", "That request is too long. Say it in shorter parts.")
    if not sv.settings.feature_orchestrator:
        raise _not_built("phase B is switched off")
    key = sv.keys.get(session.user_id)
    if key is None:
        raise ApiError(409, "no_key", "Your Dolibarr key is not stored. Sign in again.")
    result = sv.orchestrator.handle(body.text, session, sv.client(key))
    return CommandResponse(**asdict(result), trace_id=trace_id.get())


@router.post("/confirm")
def confirm(body: ConfirmRequest, session: Session = Depends(csrf_session)):
    raise _not_built("phase D")


@router.post("/cancel")
def cancel(body: CancelRequest, session: Session = Depends(csrf_session)):
    raise _not_built("phase D")
