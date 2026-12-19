"""Request and response bodies. Unknown fields are refused."""

from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class LoginRequest(_Strict):
    username: str = Field(min_length=1, max_length=100)
    password: SecretStr = Field(min_length=1, max_length=200)


class KeyRequest(_Strict):
    api_key: SecretStr = Field(min_length=8, max_length=200)


class CommandRequest(_Strict):
    text: str = Field(min_length=1, max_length=8000)  # the configured, tighter limit is checked in the route


class ConfirmRequest(_Strict):
    token: str = Field(min_length=1, max_length=200)
    challenge: str | None = Field(default=None, max_length=20)


class CancelRequest(_Strict):
    token: str = Field(min_length=1, max_length=200)


class CommandResponse(BaseModel):
    kind: Literal["clarify", "confirm", "done", "blocked", "error"]
    screen: str
    spoken: str
    choices: list[str]
    token: str | None = None
    sensitive: bool = False
    challenge: str | None = None
    link: str = ""
    steps: list[str] = []
    trace_id: str


class PanelConfig(BaseModel):
    speech_language: str
    speech_timeout_seconds: int
    stop_phrase: str
    speech_engine: str = "local"


class Me(BaseModel):
    user_id: str
    login: str
    display_name: str
    roles: list[str]
    csrf_token: str
    expires_at: datetime


class Health(BaseModel):
    status: str
    dolibarr: str


class ErrorBody(BaseModel):
    code: str
    message: str
    trace_id: str


class SpeakRequest(BaseModel):
    text: str = Field(min_length=1, max_length=600)
