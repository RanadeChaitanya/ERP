"""Undo handler. INTERNAL: not in the registry, never exported to the model, and it takes a LEDGER ENTRY id, never a record id.

It deletes a record only if ALL of these hold: the entry is in our ledger, it was created for the SAME user, it is not already undone,
it is inside the time window, and (for documents) Dolibarr still reports it as a draft. Every refusal has a reason code.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Callable

from .. import config
from ..dolibarr.client import DolibarrClient, DolibarrError
from ..handlers.writes import same
from .ledger import Ledger

# record_type -> (resource path, draft rule). A draft rule of None means the record type has no draft state (only the other checks apply).
UNDOABLE: dict[str, tuple[str, str | None]] = {
    "order": ("/orders/{id}", "status"), "proposal": ("/proposals/{id}", "status"), "supplier_order": ("/supplierorders/{id}", "status"),
    "invoice": ("/invoices/{id}", "status"),
    "customer": ("/thirdparties/{id}", None), "product": ("/products/{id}", None),
    "agenda_event": ("/agendaevents/{id}", None), "contact": ("/contacts/{id}", None), "task": ("/tasks/{id}", None),
}


class UndoRefused(Exception):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _status(rec: dict) -> int:
    v = rec.get("status", rec.get("statut"))
    return int(v) if v is not None else -99


class UndoHandler:
    def __init__(self, ledger: Ledger, client_for: Callable[[str], DolibarrClient], clock: Callable[[], datetime] | None = None,
                 window_minutes: int | None = None):
        self.ledger, self.client_for = ledger, client_for
        self.clock = clock or (lambda: datetime.now(timezone.utc))
        self.window = timedelta(minutes=window_minutes if window_minutes is not None else config.UNDO_WINDOW_MINUTES)

    def undo(self, user: str, entry_id: int) -> str:
        e, url = self.check(user, entry_id)
        client = self.client_for(user)
        if e.record_type == "note":
            client.request("PUT", url, {"note_private": json.loads(e.restore)["before"]})
        elif e.record_type == "change":
            change = json.loads(e.restore)
            client.request("DELETE" if change["before"] is None else "PUT", url, change["before"])
        else:
            client.request("DELETE", url)
        self.ledger.mark_undone(e.entry_id, self.clock())
        return f"Undid {e.tool.replace('_', ' ')}."

    def check(self, user: str, entry_id: int):
        """Every condition for undoing, without changing anything. Returns (entry, record path)."""
        e = self.ledger.get(entry_id) if isinstance(entry_id, int) and not isinstance(entry_id, bool) else None
        if e is None:
            raise UndoRefused("not_in_ledger", "That action was not created by this assistant, so it cannot be undone from here.")
        if e.user != user:
            raise UndoRefused("other_user", "That action was made by someone else.")
        if e.undone_at is not None:
            raise UndoRefused("already_undone", "That action was already undone.")
        if self.clock() - e.created_at > self.window:
            raise UndoRefused("expired", f"The undo window of {int(self.window.total_seconds() // 60)} minutes has passed.")
        if e.record_type == "note":
            url = e.record_id  # the record's path
            rec = self._read(user, url)
            if rec is None or _status(rec) != 0:
                raise UndoRefused("not_draft", "That record is gone or no longer a draft, so the note stays.")
            if (rec.get("note_private") or "").replace("\r\n", "\n") != json.loads(e.restore)["after"]:
                raise UndoRefused("changed", "The note was changed after that, so I will not overwrite it.")
            return e, url
        if e.record_type == "change":
            change = json.loads(e.restore)
            record = self._read(user, change["read"])
            if record is None:
                raise UndoRefused("already_gone", "That record no longer exists.")
            if "/lines" in change["path"] and _status(record) != 0:
                raise UndoRefused("not_draft", "That record is no longer a draft, so the change stays.")
            now = record if change["line"] is None else next((x for x in record.get("lines") or [] if str(x.get("id")) == str(change["line"])), None)
            if now is None or (change["after"] is not None and not same(now, change["after"])):
                raise UndoRefused("changed", "It was changed after that, so I will not overwrite it.")
            return e, change["path"]
        if e.record_type not in UNDOABLE:
            raise UndoRefused("unsupported_type", f"Undo is not available for {e.record_type}.")
        path, draft_rule = UNDOABLE[e.record_type]
        url = path.format(id=e.record_id)
        rec = self._read(user, url)
        if rec is None:
            self.ledger.mark_undone(e.entry_id, self.clock())
            raise UndoRefused("already_gone", "That record no longer exists.")
        if draft_rule and _status(rec) != 0:
            raise UndoRefused("not_draft", "That record is no longer a draft, so it cannot be undone here. Use the normal Dolibarr screen.")
        return e, url

    def _read(self, user: str, url: str):
        try:
            return self.client_for(user).get(url)  # the speaking user's own key: Dolibarr re-checks rights
        except DolibarrError as err:
            raise UndoRefused("lookup_failed", f"Could not read the record: {err}") from err

    def undo_last(self, user: str) -> str:
        e = self.ledger.last_for(user)
        if e is None:
            raise UndoRefused("nothing_to_undo", "There is nothing to undo.")
        return self.undo(user, e.entry_id)
