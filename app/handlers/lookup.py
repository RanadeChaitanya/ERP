"""One flexible read for questions the fixed tools cannot answer: filter, sort, total and group any sales record.
Goes through the user's own REST calls, so Dolibarr's permissions apply. All values are compared here, never put into
a query string, so nothing the model says reaches sqlfilters."""

from __future__ import annotations

from datetime import date

from .reads import INVOICE_STATUS, ORDER_STATUS, QUOTE_STATUS, SHOWN, ReadResult, _listing, _names, _rows
from .writes import NeedsAnswer, _money, _one

FETCH = 500  # records per page
PAGES = 10  # shortcut: the newest 5000 records; more than that is reported as "+" and totals are then a floor
PATHS = {"customers": "/thirdparties", "contacts": "/contacts", "products": "/products", "quotes": "/proposals", "orders": "/orders", "invoices": "/invoices"}
STATUSES = {
    "quotes": QUOTE_STATUS,
    "orders": ORDER_STATUS,
    "invoices": INVOICE_STATUS,
}
# money that never happened or is not yet agreed: left out of totals
NOT_COUNTED = {"draft", "cancelled", "declined", "abandoned"}
DOCUMENTS = tuple(STATUSES)


def _when(r: dict) -> date | None:
    ts = r.get("date") or r.get("date_commande") or r.get("datep") or r.get("date_creation") or r.get("datec")
    return date.fromtimestamp(int(ts)) if ts else None


def _day_arg(a: dict, key: str) -> date | None:
    try:
        return date.fromisoformat(a[key]) if a.get(key) else None
    except ValueError:
        raise NeedsAnswer("Which date do you mean?") from None


def search_records(c, a):
    kind = a["record_type"]
    document = kind in DOCUMENTS
    params = {"sortfield": "t.rowid", "sortorder": "DESC", "limit": FETCH}
    if kind == "customers":
        params["mode"] = 1
    title = kind
    if a.get("customer_name") and kind not in ("customers", "products"):
        party = _one(c, "thirdparty", a["customer_name"])
        params["thirdparty_ids"] = party["id"]
        title += f" for {party['name']}"
    rows: list[dict] = []
    for page in range(PAGES):
        got = _rows(c, PATHS[kind], **params, **({"page": page} if page else {}))
        rows += got
        if len(got) < FETCH:
            break
    truncated = len(rows) >= FETCH * PAGES

    def label(r: dict) -> str:
        if kind == "contacts":
            return f"{r.get('firstname') or ''} {r.get('lastname') or ''}".strip()
        return r.get("name") or r.get("label") or r.get("ref") or str(r.get("id"))

    def status(r: dict) -> str:
        return STATUSES[kind].get(int(r.get("status", r.get("statut")) or 0), "?") if document else ""

    def amount(r: dict) -> float:
        return float(r.get("total_ttc") or 0) if document else float(r.get("price") or 0)

    name = _names(c)
    if text := (a.get("text") or "").lower().strip():
        rows = [r for r in rows if text in f"{label(r)} {r.get('ref') or ''} {r.get('town') or ''}".lower()]
    if wanted := a.get("status"):
        if not document:
            raise NeedsAnswer("Only quotes, orders and invoices have a status.")
        rows = [r for r in rows if status(r) == ("confirmed" if wanted == "open" and kind == "orders" else wanted)]
        title = f"{wanted} {title}"
    start, end = _day_arg(a, "date_from"), _day_arg(a, "date_to")
    if start or end:
        rows = [r for r in rows if (d := _when(r)) and (not start or d >= start) and (not end or d <= end)]
        title += f" from {start or 'the start'} to {end or 'now'}"
    if (minimum := a.get("min_amount")) is not None:
        rows = [r for r in rows if amount(r) >= minimum]
        title += f" of at least {_money(minimum)}"
    limit = min(int(a.get("limit") or SHOWN), 50)
    low_first = a.get("order") == "lowest or oldest first"
    sort = a.get("sort_by") or "date"

    if a.get("group_by") == "customer":
        if not document:
            raise NeedsAnswer("Grouping by customer works for quotes, orders and invoices.")
        totals: dict[str, list[float]] = {}
        for r in rows:
            if a.get("status") or status(r) not in NOT_COUNTED:
                entry = totals.setdefault(str(r.get("socid")), [0.0, 0])
                entry[0] += amount(r)
                entry[1] += 1
        ranked = sorted(totals.items(), key=lambda kv: kv[1][0], reverse=not low_first)[:limit]
        lines = [f"{name(socid)}: {_money(total)} from {count:g} {kind if count != 1 else kind[:-1]}" for socid, (total, count) in ranked]
        note = "" if a.get("status") else " (drafts and cancelled left out)"
        return _listing(f"Customers by total of {title}{note}", lines, f"No {title}.")

    keys = {"date": lambda r: str(_when(r) or ""), "total": amount, "name": lambda r: label(r).lower()}
    rows.sort(key=keys[sort], reverse=not low_first and sort != "name")
    shown = rows[:limit]

    def line(r: dict) -> str:
        if document:
            return f"{r['ref']}, {name(r.get('socid'))}, {_money(amount(r))}, {status(r)}, {_when(r) or 'no date'}"
        if kind == "products":
            return f"{label(r)} ({r.get('ref')}): {_money(amount(r))}"
        return f"{label(r)}" + (f", {r['town']}" if r.get("town") else "")

    count = f"{len(rows)}{'+' if truncated else ''} {title}"
    if document:
        count += f", {_money(sum(amount(r) for r in rows if a.get('status') or status(r) not in NOT_COUNTED))} in total"
    if not rows:
        return ReadResult(f"No {title}.", f"No {title}.")
    lines = [line(r) for r in shown]
    more = f"\n... {len(rows) - len(shown)} more not listed" if len(rows) > len(shown) else ""
    screen = f"Found {count}:\n" + "\n".join(lines) + more
    return ReadResult(screen, f"Found {count}. " + ". ".join(lines[:3]) + (". The rest is on screen." if len(lines) > 3 else "."))


HANDLERS = {"search_records": search_records}
