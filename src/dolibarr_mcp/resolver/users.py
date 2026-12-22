"""Narrow, internal lookup of colleagues for the resolver. NOT a tool and never exported to the model.
GET /users returns about 130 fields per user, including password hash, salary and login IPs, so this handler asks for the
minimum and then keeps ONLY an allowlist even if Dolibarr returns more."""
from __future__ import annotations

from ..dolibarr.client import DolibarrClient

ALLOWED = ("id", "display_name")
REQUEST_FIELDS = "id,firstname,lastname,statut"


def _clean(row: dict) -> dict:
    name = " ".join(x for x in (row.get("firstname"), row.get("lastname")) if x).strip()
    return {"id": str(row["id"]), "display_name": name}


def find_user(client: DolibarrClient, name: str, limit: int = 10) -> list[dict]:
    term = name.replace("'", "").strip()
    if not term:
        return []
    flt = f"((t.firstname:like:'%{term}%') or (t.lastname:like:'%{term}%')) and (t.statut:=:1)"
    rows = client.get("/users", sqlfilters=flt, limit=limit, properties=REQUEST_FIELDS) or []
    return [_clean(r) for r in rows if str(r.get("statut", "1")) == "1"]


def current_user_id(client: DolibarrClient) -> int:
    """The speaking user's own id (an agenda event needs an owner). Everything else in the answer is dropped here."""
    return int(client.get("/users/info")["id"])
