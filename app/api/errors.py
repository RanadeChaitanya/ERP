"""One error shape for everything: {code, message, trace_id}. Messages are written for the person, never the upstream text."""

from __future__ import annotations

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from ..dolibarr import errors as dolibarr
from ..observability.tracing import trace_id
from ..security.crypto import DecryptError

log = logging.getLogger("api")

DOLIBARR_STATUS = {dolibarr.NotFound: 404, dolibarr.Forbidden: 403, dolibarr.Unauthorized: 401, dolibarr.ValidationFailed: 422, dolibarr.Conflict: 409, dolibarr.Timeout: 504}


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str):
        super().__init__(message)
        self.status, self.code, self.message = status, code, message


def error_response(status: int, code: str, message: str) -> JSONResponse:
    return JSONResponse({"code": code, "message": message, "trace_id": trace_id.get()}, status_code=status)


def install(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    def _api(_: Request, e: ApiError):
        return error_response(e.status, e.code, e.message)

    @app.exception_handler(dolibarr.DolibarrError)
    def _dolibarr(_: Request, e: dolibarr.DolibarrError):
        return error_response(DOLIBARR_STATUS.get(type(e), 502), e.code, e.user_message)

    @app.exception_handler(DecryptError)
    def _key(_: Request, e: DecryptError):
        log.error("stored key cannot be decrypted")
        return error_response(500, "key_unreadable", "Your stored key cannot be read. Sign in again or ask an administrator.")

    @app.exception_handler(RequestValidationError)
    def _invalid(_: Request, e: RequestValidationError):
        fields = ", ".join(sorted({str(err["loc"][-1]) for err in e.errors()}))  # names only, never the submitted values
        return error_response(422, "invalid_request", f"The request is not valid: check {fields}.")

    @app.exception_handler(HTTPException)
    def _http(_: Request, e: HTTPException):
        return error_response(e.status_code, "http_error", "That request is not available.")
