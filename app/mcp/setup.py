"""One-time setup. Asks for the Dolibarr address and the person's own API key (typed, never on the command line),
checks them against Dolibarr, stores the key encrypted, and writes only mcp.env.

The encryption secret sits on the same computer, so this protects against a copied key database, not against someone
(or a program) that can read this whole folder."""

from __future__ import annotations

import getpass
import json
import secrets
import sys
from pathlib import Path

from cryptography.fernet import Fernet
from dotenv import dotenv_values

from ..config import ROOT
from ..dolibarr.client import DolibarrClient
from ..security.roles import load_role_map
from .server import ENV_FILES, STARTUP_ERRORS, key_store, settings_from_files
from .service import make_session

API = "/api/index.php"


def api_url(typed: str) -> str:
    """'localhost:8081' or a pasted page address -> the API's base address."""
    url = typed.strip().rstrip("/")
    if "://" not in url:
        url = "http://" + url
    url = url.removesuffix("/index.php") if not url.endswith(API) else url
    return url if url.endswith(API) else url + API


def write_env(path: Path, values: dict[str, str]) -> None:
    kept = {k: v for k, v in (dotenv_values(path) if path.exists() else {}).items() if v is not None}
    path.write_text("".join(f"{k}={v}\n" for k, v in {**kept, **values}.items()), encoding="utf-8")


def setup() -> None:
    have = {k: v for f in ENV_FILES if f.exists() for k, v in dotenv_values(f).items() if v}
    default = have.get("DOLIBARR_BASE_URL", "http://localhost" + API)
    url = api_url(input(f"Dolibarr address [{default}]: ") or default)
    if url.startswith("http://") and url.split("//")[1].split("/")[0].split(":")[0] not in ("localhost", "127.0.0.1"):
        print("Warning: this address is not https, so your key crosses the network unprotected.")
    new = {"DOLIBARR_BASE_URL": url}
    if not have.get("KEY_ENCRYPTION_SECRET"):
        new["KEY_ENCRYPTION_SECRET"] = Fernet.generate_key().decode()
    if not have.get("SESSION_SECRET"):
        new["SESSION_SECRET"] = secrets.token_urlsafe(48)
    write_env(ROOT / "mcp.env", new)

    key = getpass.getpass("Your Dolibarr API key (Dolibarr: your user card > API key): ").strip()
    s = settings_from_files()
    client = DolibarrClient(key, base_url=url)
    try:
        who = make_session(s, client, load_role_map(s.role_map_file))
    except STARTUP_ERRORS as e:
        sys.exit(f"Could not use that key: {e}\nCheck that Dolibarr is running and its REST API module is on. Nothing was stored.")
    key_store(s).put(who.user_id, key)
    write_env(ROOT / "mcp.env", {"DOLIBARR_MCP_USER_ID": who.user_id})

    python, script = Path(sys.executable).as_posix(), (ROOT / "run_mcp.py").as_posix()
    print(f"\nStored the key for {who.login} (roles: {', '.join(who.roles)}).")
    print(f'\nClaude Code:\n  claude mcp add --scope user dolibarr -- "{python}" "{script}"')
    print("\nClaude Desktop and other clients, in their MCP config file:")
    print(json.dumps({"mcpServers": {"dolibarr": {"command": python, "args": [script]}}}, indent=2))
