"""Typed Dolibarr failures. `str(error)` is safe to show a person: the upstream body is never part of it."""

from __future__ import annotations


class DolibarrError(Exception):
    code = "dolibarr_error"
    user_message = "Dolibarr could not complete that. Please use the normal Dolibarr screen."

    def __init__(self, status: int | None = None):
        super().__init__(self.user_message)
        self.status = status


class NotFound(DolibarrError):
    code, user_message = "not_found", "That record was not found in Dolibarr."


class Forbidden(DolibarrError):
    code, user_message = "forbidden", "Your Dolibarr account does not have permission to do that."


class Unauthorized(DolibarrError):
    code, user_message = "unauthorized", "Dolibarr did not accept your key. Sign in again."


class ValidationFailed(DolibarrError):
    code, user_message = "validation_failed", "Dolibarr rejected the details of that request."


class Conflict(DolibarrError):
    code, user_message = "conflict", "That record changed or already exists."


class ServerError(DolibarrError):
    code, user_message = "server_error", "Dolibarr had an internal error."


class Timeout(DolibarrError):
    code, user_message = "timeout", "Dolibarr did not answer in time."


def error_for(status: int) -> DolibarrError:
    kinds = {400: ValidationFailed, 401: Unauthorized, 403: Forbidden, 404: NotFound, 409: Conflict, 422: ValidationFailed}
    return kinds.get(status, ServerError if status >= 500 else DolibarrError)(status)
