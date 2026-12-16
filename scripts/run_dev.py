"""Start the service on http://localhost:8000.  `--init` first writes a .env with fresh secrets, pointed at the demo instance."""

from __future__ import annotations

import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def init() -> None:
    from cryptography.fernet import Fernet

    env = ROOT / ".env"
    if env.exists():
        raise SystemExit(".env already exists; not overwriting it")
    env.write_text(
        f"KEY_ENCRYPTION_SECRET={Fernet.generate_key().decode()}\nSESSION_SECRET={secrets.token_urlsafe(48)}\nDOLIBARR_BASE_URL=http://127.0.0.1:8081/api/index.php\nFEATURE_ORCHESTRATOR=true\nFEATURE_WEB_PANEL=true\nFEATURE_POLICY_GATE=true\nDOLIBARR_ADVANCED_PERMS=false\n",
        encoding="utf-8",
    )
    print("wrote .env (demo instance on port 8081)")


if __name__ == "__main__":
    if "--init" in sys.argv:
        init()
    import uvicorn

    from app.config import ConfigError, load_settings

    try:
        load_settings()
    except ConfigError as e:
        raise SystemExit(str(e)) from None
    uvicorn.run("app.main:create_app", factory=True, host="127.0.0.1", port=8000, access_log=False, app_dir=str(ROOT))
