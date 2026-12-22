"""All settings, from the environment or `.env`. No secret has a default.

The service calls `load_settings()` at startup and fails loudly there. The module constants below exist so the registry
code and its tests can read non-secret values without any secrets being configured.
Dump the effective settings with secrets masked:  python -m dolibarr_mcp.config
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

from cryptography.fernet import Fernet
from pydantic import AnyHttpUrl, Field, SecretStr, ValidationError, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PACKAGE_DIR = Path(__file__).resolve().parent
DATA = PACKAGE_DIR / "data"  # files shipped inside the package: payment methods and the role map
_CHECKOUT = PACKAGE_DIR.parent.parent
# ROOT is where .env, mcp.env and the databases live: the project folder when run from a checkout, else ~/.dolibarr-mcp (an installed copy)
ROOT = _CHECKOUT if (_CHECKOUT / "pyproject.toml").exists() and (_CHECKOUT / "src").is_dir() else Path.home() / ".dolibarr-mcp"


class ConfigError(Exception):
    """A required setting is missing or malformed. The message names the setting, never its value."""


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", env_file_encoding="utf-8", extra="ignore")

    dolibarr_base_url: AnyHttpUrl = AnyHttpUrl("http://localhost/api/index.php")
    dolibarr_timeout_seconds: float = Field(30, gt=0)
    dolibarr_read_retries: int = Field(2, ge=0, le=5)

    llm_provider: str = "deepseek"
    llm_model: str = "deepseek-flash"
    llm_temperature: float = Field(0, ge=0, le=1)  # local provider only: current Claude models reject it
    llm_api_key: SecretStr | None = None  # key for LLM_PROVIDER=deepseek
    llm_max_output_tokens: int = Field(4000, ge=256)
    llm_timeout_seconds: float = Field(30, gt=0)
    llm_max_retries: int = Field(2, ge=0, le=5)
    llm_local_base_url: AnyHttpUrl = AnyHttpUrl("http://127.0.0.1:11434/v1")
    llm_price_input_per_mtok: float = Field(2.0, ge=0)
    llm_price_output_per_mtok: float = Field(10.0, ge=0)
    index_budget_tokens: int = Field(6000, gt=0)  # size limit for the tool list shown to a model (checked by tests/registry)
    picker_max_sections: int = Field(3, gt=0)
    conversation_window_turns: int = Field(4, ge=0)
    payment_methods_file: Path = DATA / "payment_methods.json"
    role_map_file: Path = DATA / "role_map.json"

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

    key_encryption_secret: SecretStr | None = None
    key_encryption_secret_previous: SecretStr | None = None  # set only while rotating

    key_store_path: Path = ROOT / "var" / "keys.db"
    audit_database_url: str = "sqlite:///var/audit.db"
    active_release_id: str = "dev"
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"

    # MCP server (python -m dolibarr_mcp); see docs/mcp.md
    dolibarr_api_key: SecretStr | None = None  # instead of the stored key, for clients that pass it in their own config
    dolibarr_mcp_user_id: str = ""  # whose stored key the MCP server uses; written by `python -m dolibarr_mcp setup`
    dolibarr_mcp_toolsets: str = ""  # empty = every area the person may use; else e.g. "sales_orders,invoices"
    dolibarr_mcp_wait_seconds: int = Field(45, ge=0, le=600)  # how long a tool call waits for the Confirm click before answering "still waiting"

    # a request of up to this many steps runs without a Confirm when every change in it can be undone and has no warning; 0 = always ask
    dolibarr_mcp_no_confirm_steps: int = Field(3, ge=0, le=30)


    @field_validator("key_encryption_secret", "key_encryption_secret_previous")
    @classmethod
    def _fernet_key(cls, v: SecretStr | None) -> SecretStr | None:
        if v is not None:
            Fernet(v.get_secret_value())  # raises ValueError unless it is 32 url-safe base64 bytes
        return v


REQUIRED = ("key_encryption_secret",)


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
