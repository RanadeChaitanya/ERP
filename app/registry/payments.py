"""Payment method map: what people say -> Dolibarr payment-type id. Config, checked at startup, never looked up per request
(the dictionary endpoint is in the blocked setup area)."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from .. import config


class PaymentConfigError(Exception):
    pass


@dataclass(frozen=True)
class MethodChoice:
    status: str            # ok | ask
    method: str | None = None
    payment_id: int | None = None
    question: str = ""


def load_map(path: Path | None = None) -> dict[str, dict]:
    path = path or config.PAYMENT_METHODS_FILE
    try:
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise PaymentConfigError(f"Cannot read the payment method map {path}: {e}") from e
    methods = {k: v for k, v in raw.items() if not k.startswith("_")}
    for name, v in methods.items():
        if not isinstance(v, dict) or not isinstance(v.get("id"), int) or not v.get("code"):
            raise PaymentConfigError(f"Payment method {name!r} needs an integer 'id' and a 'code' in {path}")
    return methods


def verify_at_startup(client, methods: dict[str, dict] | None = None) -> None:
    """Fail with a clear message if any configured id is missing, inactive, or has a different code in Dolibarr.
    Run once at startup with a key that can read payment types (facture, commande or propal read right). It is not a model tool."""
    methods = methods or load_map()
    live = client.get("/setup/dictionary/payment_types") or []
    by_id = {int(x["id"]): x for x in live}
    problems = []
    for name, v in methods.items():
        row = by_id.get(v["id"])
        if row is None:
            problems.append(f"'{name}': id {v['id']} is not an active payment type in Dolibarr (active ids: {sorted(by_id)})")
        elif row["code"] != v["code"]:
            problems.append(f"'{name}': id {v['id']} is {row['code']} in Dolibarr, but the map says {v['code']}")
    if problems:
        raise PaymentConfigError("Payment method map does not match Dolibarr:\n  " + "\n  ".join(problems))


def _n(s: str) -> str:
    return re.sub(r"[^a-z ]", "", s.lower()).strip()


def resolve_method(text: str, methods: dict[str, dict] | None = None) -> MethodChoice:
    """An unknown method is never guessed: the assistant asks."""
    methods = methods or load_map()
    t = _n(text)
    for name, v in methods.items():
        if t == _n(name) or t in {_n(a) for a in v.get("aliases", [])}:
            return MethodChoice("ok", name, v["id"])
    names = list(methods)
    return MethodChoice("ask", question=f"I don't have {text!r} as a payment method. Was it " + ", ".join(names[:-1]) + f" or {names[-1]}?")
