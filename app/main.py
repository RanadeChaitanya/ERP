"""The service. Run for development with scripts/run_dev.py."""

from __future__ import annotations

import threading

import logging

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from .api import errors, routes
from .api.dependencies import Services
from .config import ROOT, Settings, load_settings
from .dolibarr.client import shared_http
from .llm.adapter import ModelAdapter
from .llm.providers import build_adapter
from .observability.logs import setup_logging
from .observability.tracing import new_trace_id
from .orchestrator.orchestrator import Orchestrator
from .security.auth import DolibarrPasswordAuthenticator, LoginGuard
from .security.crypto import Vault
from .security.keys import KeyStore
from .security.roles import load_role_map
from .security.sessions import SessionManager

log = logging.getLogger("http")


def create_app(settings: Settings | None = None, transport: httpx.BaseTransport | None = None, model: ModelAdapter | None = None) -> FastAPI:
    """Fails here, before serving anything, if configuration is missing or wrong. `transport` is for tests."""
    s = settings or load_settings()
    setup_logging(s.log_level)
    http = shared_http(s.dolibarr_timeout_seconds, transport)
    previous = s.key_encryption_secret_previous
    vault = Vault(s.key_encryption_secret.get_secret_value(), previous.get_secret_value() if previous else None)
    app = FastAPI(title="Voice layer for Dolibarr", docs_url=None, redoc_url=None, openapi_url=None)
    services = Services(
        settings=s,
        http=http,
        sessions=SessionManager(s.session_secret.get_secret_value(), s.session_ttl_minutes),
        keys=KeyStore(s.key_store_path, vault),
        guard=LoginGuard(s.login_max_failures, s.login_lockout_seconds, s.login_rate_per_minute),
        authenticator=None,
        role_map=load_role_map(s.role_map_file),
        orchestrator=Orchestrator(s, model or build_adapter(s)),
    )
    services.authenticator = DolibarrPasswordAuthenticator(services.client)
    app.state.services = services
    if s.stt_warmup and s.speech_engine == "local":
        from .api.dependencies import local_speech

        threading.Thread(target=lambda: local_speech(services).warm(), daemon=True).start()
    errors.install(app)
    app.include_router(routes.router)
    if s.feature_web_panel:
        app.mount("/", StaticFiles(directory=ROOT / "web", html=True), name="panel")  # after the API: routes win

    @app.middleware("http")
    async def guard(request: Request, call_next):
        new_trace_id()
        origin = request.headers.get("origin")
        own = f"{request.url.scheme}://{request.url.netloc}"
        if request.method not in ("GET", "HEAD", "OPTIONS") and origin and origin != own and origin not in s.allowed_origins:
            response = errors.error_response(403, "bad_origin", "Requests from that site are not allowed.")
        else:
            try:
                response = await call_next(request)
            except Exception:  # last resort: log with the trace id, tell the person nothing internal
                log.exception("unhandled error", extra={"fields": {"path": request.url.path}})
                response = errors.error_response(500, "internal", "Something went wrong. Please use the normal Dolibarr screen.")
        response.headers["X-Trace-Id"] = response.headers.get("X-Trace-Id") or errors.trace_id.get()
        response.headers["Content-Security-Policy"] = f"default-src 'self'; media-src 'self' blob:; frame-ancestors {s.panel_frame_ancestors}; base-uri 'none'; form-action 'self'"
        response.headers["X-Content-Type-Options"] = "nosniff"
        log.info("request", extra={"fields": {"method": request.method, "path": request.url.path, "status": response.status_code}})
        return response

    app.add_middleware(CORSMiddleware, allow_origins=s.allowed_origins, allow_credentials=True, allow_methods=["GET", "POST"], allow_headers=["Content-Type", "X-CSRF-Token"])
    return app
