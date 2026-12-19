"""Sends one confirmed write, once. Never retries; after a timeout it reads back before saying anything."""

from __future__ import annotations

import json
from dataclasses import dataclass, replace

from ..dolibarr.client import DolibarrClient
from ..dolibarr.errors import DolibarrError, Timeout
from ..handlers.writes import Prepared, Refused, commit, read_back, same

# tool -> (undo record type, list path, sort field), for the tools that create a record
CREATES = {
    "create_draft_order": ("order", "/orders", "t.rowid"),
    "create_customer": ("customer", "/thirdparties", "t.rowid"),
    "create_product": ("product", "/products", "t.rowid"),
    "create_order_from_quote": ("order", "/orders", "t.rowid"),
    "create_draft_quote": ("proposal", "/proposals", "t.rowid"),
    "create_draft_supplier_order": ("supplier_order", "/supplierorders", "t.rowid"),
    "create_invoice_from_order": ("invoice", "/invoices", "t.rowid"),
    "create_draft_invoice": ("invoice", "/invoices", "t.rowid"),
    "create_contact": ("contact", "/contacts", "t.rowid"),
    "create_task": ("task", "/tasks", "t.rowid"),
    "create_agenda_event": ("agenda_event", "/agendaevents", "t.id"),
}


@dataclass(frozen=True)
class Outcome:
    ok: bool
    message: str
    record_type: str = ""
    record_id: str = ""
    restore: str | None = None
    unknown: bool = False


def _newest(client: DolibarrClient, tool: str) -> list[dict]:
    _, path, sort = CREATES[tool]
    return client.get(path, sortfield=sort, sortorder="DESC", limit=5) or []


def _label(client: DolibarrClient, tool: str, record_id: str) -> str:
    kind, path, _ = CREATES[tool]
    try:
        rec = client.get(f"{path}/{record_id}") or {}
    except DolibarrError:
        rec = {}  # the write happened; a failed look-up only costs the reference in the message
    name = rec.get("name") or rec.get("label") or rec.get("lastname") if kind in ("contact", "agenda_event", "customer", "product") else rec.get("ref")
    return f"{kind.replace('_', ' ')} {name or record_id}"


def _happened(client: DolibarrClient, p: Prepared, before: set[str]) -> str | None:
    """After a timeout: the new record id, "" if a change to an existing record is visible, None if we cannot tell."""
    if p.tool in CREATES:
        body = p.body or {}
        keys = [k for k in ("socid", "label", "ref", "lastname", "name") if k in body]
        new = [r for r in _newest(client, p.tool) if str(r["id"]) not in before and all(str(r.get(k)) == str(body[k]) for k in keys)]
        return str(new[0]["id"]) if len(new) == 1 else None
    if p.expect:
        return "" if same(read_back(client, *(p.verify or (p.path, None))), p.expect) else None
    if p.tool in ("validate_order", "validate_invoice"):
        rec = client.get(p.path.removesuffix("/validate"))
        return "" if int(rec.get("status", rec.get("statut"))) != 0 else None
    if p.tool == "add_note_to_record":
        return "" if (client.get(p.path).get("note_private") or "").replace("\r\n", "\n") == p.body["note_private"] else None
    if p.tool == "record_payment":
        rec = client.get(f"/invoices/{p.before['invoice_id']}")
        return "" if float(rec.get("remaintopay") or 0) < p.before["balance"] - 0.005 else None
    return None


def _done(client: DolibarrClient, p: Prepared, record_id: str) -> Outcome:
    if p.tool in CREATES:
        return Outcome(True, f"Done. Created {_label(client, p.tool, record_id)}.", CREATES[p.tool][0], record_id)
    if p.tool == "add_note_to_record":
        restore = json.dumps({"before": p.before["note_private"], "after": p.body["note_private"]})
        return Outcome(True, "Done. The note was added.", "note", p.path, restore)
    if p.undo:
        undo = dict(p.undo)
        if undo.get("new_line"):
            undo["line"], undo["path"] = record_id, f"{undo['new_line']}/{record_id}"
        return Outcome(True, f"Done. {p.done}", "change", p.path, json.dumps({"path": p.path, **undo}))
    # no undo, but still recorded, so "undo that" refuses instead of reaching back to an older action
    if p.done:
        return Outcome(True, f"Done. {p.done}", "final", p.path)
    if p.tool == "record_payment":
        return Outcome(True, "Done. The payment was recorded.", "payment", p.path)
    try:
        ref = client.get(p.path.removesuffix("/validate"))["ref"]
    except (DolibarrError, KeyError, TypeError):
        ref = ""  # the order is confirmed either way
    what = "invoice is validated" if p.tool == "validate_invoice" else "order is confirmed"
    return Outcome(True, f"Done. The {what}{f' as {ref}' if ref else ''}.", "validation", p.path)


def _new_number(client: DolibarrClient, p: Prepared, out: Outcome) -> Outcome:
    """Validating a quote gives it a new number. Say it, so the person (and a later step) can still name that quote."""
    if p.tool != "validate_quote" or not out.ok:
        return out
    try:
        ref = client.get(p.path.removesuffix("/validate"))["ref"]
    except (DolibarrError, KeyError, TypeError):
        return out  # validated either way
    return replace(out, message=f"{out.message} Its number is now {ref}.")


def execute(client: DolibarrClient, p: Prepared) -> Outcome:
    try:
        before = {str(r["id"]) for r in _newest(client, p.tool)} if p.tool in CREATES else set()
    except DolibarrError as e:
        return Outcome(False, f"{e.user_message} Nothing was changed.")
    try:
        out = commit(client, p)
    except Refused as e:
        return Outcome(False, str(e))
    except Timeout:
        try:
            found = _happened(client, p, before)
        except DolibarrError:
            found = None
        if found is None:
            message = "Dolibarr did not answer in time, and I cannot tell whether it happened. Check in Dolibarr before asking again."
            return Outcome(False, message, unknown=True)
        return _done(client, p, found)
    except DolibarrError as e:
        return Outcome(False, f"{e.user_message} I did not get a confirmation that anything changed.")
    record_id = out.get("id") if isinstance(out, dict) else out
    return _new_number(client, p, _done(client, p, str(record_id)))
