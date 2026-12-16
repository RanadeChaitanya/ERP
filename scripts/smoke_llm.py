"""Live smoke test: five read requests through the REAL model against the demo instance. Costs a little money.

python scripts/smoke_llm.py      needs the model key in .env and the demo instance on port 8081
"""

from __future__ import annotations

import json
import logging
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from fastapi.testclient import TestClient

from app.config import load_settings
from app.main import create_app

DEMO_URL = "http://127.0.0.1:8081/"
REQUESTS = [
    "Find the customer Sharma Traders",
    "How many of the electrician starter kit are in stock?",
    "Which invoices are overdue?",
    "Show open orders for Sharma Trading Company",
    "What is on my agenda today?",
]


class Calls(logging.Handler):
    def __init__(self):
        super().__init__()
        self.items: list[dict] = []

    def emit(self, record):
        if record.getMessage() == "model_call":
            self.items.append(record.fields)


def main() -> None:
    s = load_settings(key_store_path=Path("var/smoke-keys.db"), feature_orchestrator=True)
    if not str(s.dolibarr_base_url).startswith(DEMO_URL):
        raise SystemExit("refusing: DOLIBARR_BASE_URL is not the demo instance")
    name = "llm_api_key" if s.llm_provider == "deepseek" else "anthropic_api_key"
    key = getattr(s, name)
    if not (key and key.get_secret_value()):
        raise SystemExit(f"{name.upper()} is empty in .env")
    print(f"provider {s.llm_provider}, model {s.llm_model}")
    password = json.loads(Path("D:/ERP/secrets/demo-users.txt").read_text(encoding="utf-8"))["demo_admin"]
    app = create_app(s)
    calls = Calls()
    logging.getLogger("orchestrator").addHandler(calls)
    failed = 0
    with TestClient(app, base_url="https://testserver") as web:
        me = web.post("/login", json={"username": "demo_admin", "password": password}).json()
        web.headers["X-CSRF-Token"] = me["csrf_token"]
        for text in REQUESTS:
            before, started = len(calls.items), time.monotonic()
            answer = web.post("/command", json={"text": text}).json()
            mine = calls.items[before:]
            failed += answer.get("kind") not in ("done", "clarify")
            tokens_in, tokens_out = sum(c.get("tok_in", 0) for c in mine), sum(c.get("tok_out", 0) for c in mine)
            print(f"\n> {text}\n  {answer.get('kind')}: {str(answer.get('spoken') or answer.get('message'))[:200]}")
            print(f"  {time.monotonic() - started:.1f}s, {len(mine)} model call(s), tokens in {tokens_in} out {tokens_out}, cost ${sum(c.get('cost_usd', 0) for c in mine):.4f}")
    app.state.services.keys._db.close()  # Windows will not delete an open file
    Path("var/smoke-keys.db").unlink(missing_ok=True)
    raise SystemExit(f"{failed} of {len(REQUESTS)} did not answer" if failed else 0)


if __name__ == "__main__":
    main()
