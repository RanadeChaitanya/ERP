"""All settings, from the environment or `.env`. No secret has a default.

The service calls `load_settings()` at startup and fails loudly there. The module constants below exist so the registry
code and its tests can read non-secret values without any secrets being configured.
Dump the effective settings with secrets masked:  python -m app.config
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from cryptography.fernet import Fernet
from pydantic import AnyHttpUrl, Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent


class ConfigError(Exception):
    """A required setting is missing or malformed. The message names the setting, never its value."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_file_encoding="utf-8", extra="ignore")

    dolibarr_base_url: AnyHttpUrl = AnyHttpUrl("http://localhost/api/index.php")
    dolibarr_timeout_seconds: float = Field(30, gt=0)
    dolibarr_read_retries: int = Field(2, ge=0, le=5)

    llm_provider: str = "anthropic"
    llm_model: str = "claude-sonnet-5-5"
    llm_temperature: float = Field(0, ge=0, le=1)  # local provider only: current Claude models reject it
    anthropic_api_key: SecretStr | None = None
    llm_api_key: SecretStr | None = None  # key for LLM_PROVIDER=deepseek
    llm_effort: str = "low"
    llm_max_output_tokens: int = Field(4000, ge=256)
    llm_timeout_seconds: float = Field(30, gt=0)
    llm_max_retries: int = Field(2, ge=0, le=5)
    llm_local_base_url: AnyHttpUrl = AnyHttpUrl("http://127.0.0.1:11434/v1")
    llm_price_input_per_mtok: float = Field(2.0, ge=0)
    llm_price_output_per_mtok: float = Field(10.0, ge=0)
    llm_breaker_failures: int = Field(3, ge=1)
    llm_breaker_cooldown_seconds: int = Field(60, ge=1)
    max_model_calls_per_request: int = Field(4, ge=1)
    max_tool_calls_per_request: int = Field(5, ge=1)
    conversation_ttl_seconds: int = Field(600, ge=1)
    speech_language: str = "en-IN"
    speech_timeout_seconds: int = Field(15, ge=2, le=60)
    speech_stop_phrase: str = "stop listening"
    stt_engine: str = Field("parakeet", pattern="^(parakeet|whisper)$")  # parakeet is much faster; whisper takes name hints
    stt_model_path: str = "models/whisper-small"  # faster-whisper model folder (Systran/faster-whisper-small)
    context_picker: str = Field("keyword", pattern="^(off|keyword|tiny|laya)$")  # long detailed chunks: off, chosen by words, or chosen by Laya
    laya_url: str = "http://127.0.0.1:8100"
    laya_threshold: float = Field(0.3, gt=0, lt=1)
    stt_beam_size: int = Field(1, ge=1, le=5)  # 1 is about six times faster than 5 on long sentences
    stt_threads: int = Field(6, ge=1, le=16)
    stt_warmup: bool = False  # load both speech models at start so the first request is not slow
    tts_voice_path: str = "models/piper/en_US-lessac-medium.onnx"  # Piper voice (rhasspy/piper-voices)
    panel_frame_ancestors: str = "http://127.0.0.1:8081 http://localhost:8081"  # who may show the panel in a frame (the Dolibarr module)
    prompt_names: bool = False  # give the model a short list of this company's customer and product names, as data
    speech_engine: str = Field("local", pattern="^(local|browser)$")  # which the panel uses
    index_budget_tokens: int = Field(6000, gt=0)
    picker_max_sections: int = Field(3, gt=0)
    conversation_window_turns: int = Field(4, ge=0)
    payment_methods_file: Path = ROOT / "config" / "payment_methods.json"
    role_map_file: Path = ROOT / "config" / "role_map.json"

    confirm_ttl_seconds: int = Field(300, gt=0)
    undo_window_minutes: int = Field(10, gt=0)
    writes_per_minute: int = Field(20, gt=0)
    writes_per_session: int = Field(50, gt=0)
    r1_max_records_per_command: int = Field(5, gt=0)
    r2_max_records_per_command: int = Field(1, gt=0)
    r2_value_caps: dict[str, float] = {"sales": 500000, "accountant": 2000000, "admin": 5000000}
    # tools for Dolibarr modules this deployment does not use: never offered to the model, refused by the gate
    disabled_tools: list[str] = ["list_projects", "list_tasks", "create_task", "list_supplier_orders", "create_draft_supplier_order"]
    r2_session_value_cap: float = Field(10_000_000, gt=0)
    challenge_max_attempts: int = Field(3, ge=1)
    confirm_code_required: bool = False  # off by choice for now: every change is confirmed by a click; true brings back the typed code for sensitive ones
    duplicate_window_minutes: int = Field(60, ge=1)
    dolibarr_advanced_perms: bool = True  # must mirror Dolibarr's MAIN_USE_ADVANCED_PERMS; True is the stricter reading
    action_store_path: Path = ROOT / "var" / "actions.db"
    max_utterance_chars: int = Field(4000, gt=0)

    key_encryption_secret: SecretStr | None = None
    key_encryption_secret_previous: SecretStr | None = None  # set only while rotating
    session_secret: SecretStr | None = None
    session_ttl_minutes: int = Field(30, gt=0)
    login_max_failures: int = Field(5, gt=0)
    login_lockout_seconds: int = Field(900, gt=0)
    login_rate_per_minute: int = Field(20, gt=0)
    cookie_secure: bool = True
    allowed_origins: list[str] = ["http://localhost:8000"]

    key_store_path: Path = ROOT / "var" / "keys.db"
    audit_database_url: str = "sqlite:///var/audit.db"
    active_release_id: str = "dev"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # MCP server (python -m app.mcp); see docs/mcp.md
    dolibarr_api_key: SecretStr | None = None  # instead of the stored key, for clients that pass it in their own config
    dolibarr_mcp_user_id: str = ""  # whose stored key the MCP server uses; written by `python -m app.mcp setup`
    dolibarr_mcp_toolsets: str = ""  # empty = every area the person may use; else e.g. "sales_orders,invoices"
    dolibarr_mcp_wait_seconds: int = Field(45, ge=0, le=600)  # how long a tool call waits for the Confirm click before answering "still waiting"

    # a request of up to this many steps runs without a Confirm when every change in it can be undone and has no warning; 0 = always ask
    dolibarr_mcp_no_confirm_steps: int = Field(3, ge=0, le=30)

    feature_orchestrator: bool = False  # phase B
    feature_web_panel: bool = False  # phase C
    feature_policy_gate: bool = False  # phase D

    @field_validator("key_encryption_secret", "key_encryption_secret_previous")
    @classmethod
    def _fernet_key(cls, v: SecretStr | None) -> SecretStr | None:
        if v is not None:
            Fernet(v.get_secret_value())  # raises ValueError unless it is 32 url-safe base64 bytes
        return v

    @field_validator("session_secret")
    @classmethod
    def _long_enough(cls, v: SecretStr | None) -> SecretStr | None:
        if v is not None and len(v.get_secret_value()) < 32:
            raise ValueError("must be at least 32 characters")
        return v


REQUIRED = ("key_encryption_secret", "session_secret")


def load_settings(**overrides) -> Settings:
    """Settings for a running service: every required value present and well formed, or ConfigError."""
    try:
        s = Settings(**overrides)
    except ValidationError as e:
        bad = "; ".join(f"{'.'.join(str(x) for x in err['loc']).upper()}: {err['msg']}" for err in e.errors(include_input=False))
        raise ConfigError(f"Invalid configuration. {bad}") from None
    missing = [name.upper() for name in REQUIRED if getattr(s, name) is None]
    if missing:
        raise ConfigError(f"Missing required settings: {', '.join(missing)}. See .env.example, or run scripts/run_dev.py --init.")
    return s


_s = Settings()
DOLIBARR_BASE_URL = str(_s.dolibarr_base_url).rstrip("/")
LLM_PROVIDER = _s.llm_provider
LLM_MODEL = _s.llm_model
INDEX_BUDGET_TOKENS = _s.index_budget_tokens
PICKER_MAX_SECTIONS = _s.picker_max_sections
CONVERSATION_WINDOW_TURNS = _s.conversation_window_turns
UNDO_WINDOW_MINUTES = _s.undo_window_minutes
PAYMENT_METHODS_FILE = _s.payment_methods_file
R2_VALUE_CAPS = _s.r2_value_caps

if __name__ == "__main__":
    print(json.dumps(load_settings().model_dump(mode="json"), indent=1))  # SecretStr dumps as **********
