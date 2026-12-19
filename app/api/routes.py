"""The web routes the voice panel calls.

    /login, /logout, /me      who is using the panel (the Dolibarr password is checked once and never stored)
    /command, /command/stream one request, typed or heard; answers with a reply or a preview to confirm
    /confirm, /cancel         the person's click on a preview
    /speech/...               hearing and speaking with the models on this computer
    /admin/audit              who asked for what (admins and auditors only)

Every route that changes something needs the session cookie and the CSRF token."""

from __future__ import annotations

import time

import contextvars
import json
import logging
import queue
import threading
from dataclasses import asdict

import httpx
from fastapi import APIRouter, Depends, Request, Response
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import StreamingResponse

from ..observability.tracing import trace_id
from ..security.auth import AuthFailed, identity_for
from ..security.roles import voice_roles
from ..security.sessions import Session
from .dependencies import COOKIE, Services, csrf_session, current_session, local_speech, services
from .errors import ApiError
from .schemas import CancelRequest, CommandRequest, CommandResponse, ConfirmRequest, Health, KeyRequest, LoginRequest, Me, PanelConfig, SpeakRequest

log = logging.getLogger("api")
router = APIRouter()


def _me(s: Session) -> Me:
    return Me(user_id=s.user_id, login=s.login, display_name=s.display_name, roles=list(s.roles), csrf_token=s.csrf, expires_at=s.expires_at)


# Order matters: refuse a locked-out name first, then check the password with Dolibarr, then keep the person's API key
# encrypted on this computer. The browser only ever gets a random session cookie, never the key.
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
    if sv.orchestrator.actions:
        sv.orchestrator.actions.forget(session.session_id)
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


def _prepare(body: CommandRequest, session: Session, sv: Services):
    """Everything that can refuse a command, checked before any work starts."""
    if len(body.text) > sv.settings.max_utterance_chars:
        raise ApiError(422, "utterance_too_long", "That request is too long. Say it in shorter parts.")
    if not sv.settings.feature_orchestrator:
        raise _not_built("phase B is switched off")
    key = sv.keys.get(session.user_id)
    if key is None:
        raise ApiError(409, "no_key", "Your Dolibarr key is not stored. Sign in again.")
    return sv.client(key)


@router.post("/command", response_model=CommandResponse)
def command(body: CommandRequest, session: Session = Depends(csrf_session), sv: Services = Depends(services)) -> CommandResponse:
    client = _prepare(body, session, sv)
    result = sv.orchestrator.handle(body.text, session, client)
    return CommandResponse(**asdict(result), trace_id=trace_id.get())


@router.post("/command/stream")
def command_stream(body: CommandRequest, session: Session = Depends(csrf_session), sv: Services = Depends(services)) -> StreamingResponse:
    """The same, as server-sent events: `status` while working, then one `result` or `error`. Nothing is replayed."""
    client = _prepare(body, session, sv)
    events: queue.Queue = queue.Queue()
    trace = trace_id.get()

    def work() -> None:
        try:
            result = sv.orchestrator.handle(body.text, session, client, lambda state: events.put(("status", {"state": state})))
            events.put(("result", CommandResponse(**asdict(result), trace_id=trace).model_dump()))
        except Exception:  # a thread's error would otherwise vanish and leave the browser waiting
            log.exception("command failed")
            events.put(("error", {"code": "internal", "message": "Something went wrong. Please use the normal Dolibarr screen.", "trace_id": trace}))

    threading.Thread(target=contextvars.copy_context().run, args=(work,), daemon=True).start()

    def stream():
        while True:
            name, data = events.get()
            yield f"event: {name}\ndata: {json.dumps(data)}\n\n"
            if name != "status":
                return

    return StreamingResponse(stream(), media_type="text/event-stream", headers={"Cache-Control": "no-store"})


@router.get("/config", response_model=PanelConfig)
def panel_config(sv: Services = Depends(services)) -> PanelConfig:
    s = sv.settings
    return PanelConfig(speech_language=s.speech_language, speech_timeout_seconds=s.speech_timeout_seconds, stop_phrase=s.speech_stop_phrase, speech_engine=s.speech_engine)


MAX_AUDIO = 8_000_000  # bytes; about a minute of compressed speech


@router.post("/speech/transcribe")
async def transcribe(request: Request, session: Session = Depends(csrf_session), sv: Services = Depends(services)) -> dict:
    """One recording in, the words and a 0..1 confidence out. Hints are this user's own customer and product names."""
    audio = await request.body()
    if not audio or len(audio) > MAX_AUDIO:
        raise ApiError(422, "bad_audio", "The recording was empty or too long.")
    key = sv.keys.get(session.user_id)
    engine = local_speech(sv)
    hint = await run_in_threadpool(engine.hint, session.user_id, sv.client(key)) if key else ""
    try:
        began = time.monotonic()
        text, confidence = await run_in_threadpool(engine.transcribe, audio, hint, sv.settings.speech_language[:2])
        log.info("transcribe", extra={"fields": {"audio_kb": len(audio) // 1024, "ms": int((time.monotonic() - began) * 1000), "chars": len(text)}})
    except Exception:
        log.exception("transcribe failed")
        raise ApiError(500, "speech_failed", "I could not hear that. Please type it instead.") from None
    return {"text": text, "confidence": confidence}


@router.post("/speech/speak")
async def speak(body: SpeakRequest, session: Session = Depends(csrf_session), sv: Services = Depends(services)) -> Response:
    try:
        wav = await run_in_threadpool(local_speech(sv).speak, body.text)
    except Exception:
        log.exception("speak failed")
        raise ApiError(500, "speech_failed", "I could not speak that.") from None
    return Response(wav, media_type="audio/wav", headers={"Cache-Control": "no-store"})


def _actions(session: Session, sv: Services):
    if sv.orchestrator.actions is None:
        raise _not_built("phase D is switched off")
    key = sv.keys.get(session.user_id)
    if key is None:
        raise ApiError(409, "no_key", "Your Dolibarr key is not stored. Sign in again.")
    return sv.orchestrator.actions, sv.client(key)


# The click on a preview. This one call may carry out several safe steps of the same request (see
# Orchestrator._carry_on), so it can take a while; the reply lists everything that was done.
@router.post("/confirm", response_model=CommandResponse)
def confirm(body: ConfirmRequest, session: Session = Depends(csrf_session), sv: Services = Depends(services)) -> CommandResponse:
    _, client = _actions(session, sv)
    return CommandResponse(**asdict(sv.orchestrator.confirm(session, client, body.token, body.challenge)), trace_id=trace_id.get())


@router.post("/cancel", response_model=CommandResponse)
def cancel(body: CancelRequest, session: Session = Depends(csrf_session), sv: Services = Depends(services)) -> CommandResponse:
    _actions(session, sv)
    return CommandResponse(**asdict(sv.orchestrator.cancel(session, body.token)), trace_id=trace_id.get())


@router.get("/admin/audit")
def audit_report(session: Session = Depends(current_session), sv: Services = Depends(services)) -> dict:
    if not {"admin", "auditor"} & set(session.roles):
        raise ApiError(403, "not_allowed", "Only admins and auditors can read the audit log.")
    return sv.orchestrator.audit.report()
