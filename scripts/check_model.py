"""Is the model ready? Checks the key in .env: balance (DeepSeek), one tool call with the real prompt size, and says what to do next.

    .venv\\Scripts\\python scripts\\check_model.py
"""
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app.config import load_settings  # noqa: E402
from app.llm.providers import build_adapter  # noqa: E402

s = load_settings()
key = s.llm_api_key.get_secret_value() if s.llm_api_key else ""
print(f"provider {s.llm_provider}, model {s.llm_model}")
if not key:
    sys.exit("LLM_API_KEY is empty: put the key in D:\\ERP\\voice-layer\\.env (LLM_API_KEY=...) and run this again.")
if s.llm_provider == "deepseek":
    r = httpx.get("https://api.deepseek.com/user/balance", headers={"Authorization": f"Bearer {key}"}, timeout=30)
    if r.status_code != 200:
        sys.exit(f"DeepSeek refused the key (HTTP {r.status_code}).")
    info = r.json()
    print("balance:", info.get("balance_infos"))
    if not info.get("is_available"):
        sys.exit("The key is valid but has no balance: top it up on the DeepSeek platform.")
tool = [{"type": "function", "function": {"name": "get_x", "description": "get x", "parameters": {"type": "object", "properties": {"a": {"type": "string"}}, "required": ["a"]}}}]
reply = build_adapter(s).complete("You are a test. " + "Dolibarr is an ERP. " * 3000, tool, [{"role": "user", "content": "Call get_x with a=hello."}])
if not reply.calls:
    sys.exit(f"The model answered but did not call the tool: {reply.text[:100]!r}")
print(f"OK: the model calls tools, {reply.tokens_in} tokens in, {reply.tokens_out} out. Restart the panel (scripts\\run_dev.py), then run the checks in docs/ready_to_test.md, section 'When the key is in'.")
