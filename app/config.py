"""Settings read from the environment (see .env.example). Nothing secret has a default."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _i(name: str, default: int) -> int:
    return int(os.environ.get(name, default))


DOLIBARR_BASE_URL = os.environ.get("DOLIBARR_BASE_URL", "http://localhost/api/index.php")
LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "anthropic")        # which tokenizer to use for budgets
LLM_MODEL = os.environ.get("LLM_MODEL", "claude-sonnet-5-5")
# Index material (overview + picked sections + chains) must fit this many tokens. Measured with app.registry.tokens.
INDEX_BUDGET_TOKENS = _i("INDEX_BUDGET_TOKENS", 6000)
PICKER_MAX_SECTIONS = _i("PICKER_MAX_SECTIONS", 3)
CONVERSATION_WINDOW_TURNS = _i("CONVERSATION_WINDOW_TURNS", 4)
UNDO_WINDOW_MINUTES = _i("UNDO_WINDOW_MINUTES", 10)
PAYMENT_METHODS_FILE = Path(os.environ.get("PAYMENT_METHODS_FILE", ROOT / "config" / "payment_methods.json"))
# R2 value caps per role, in company currency. The policy gate enforces them later; they are declared here as data.
R2_VALUE_CAPS = {"sales": 500000, "accountant": 2000000, "admin": 5000000}
