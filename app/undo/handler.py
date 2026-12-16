"""Undo handler. INTERNAL: not in the registry, never exported to the model, and it takes a LEDGER ENTRY id, never a record id.

It deletes a record only if ALL of these hold: the entry is in our ledger, it was created for the SAME user, it is not already undone,
it is inside the time window, and (for documents) Dolibarr still reports it as a draft. Every refusal has a reason code.
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Callable

from .. import config
from ..dolibarr.client import DolibarrClient, DolibarrError
from .ledger import Ledger

# record_type -> (resource path, draft rule). A draft rule of None means the record type has no draft state (only the other checks apply).
UNDOABLE: dict[str, tuple[str, str | None]] = {
    "order": ("/orders/{id}", "status"), "proposal": ("/proposals/{id}", "status"), "supplier_order": ("/supplierorders/{id}", "status"),
    "invoice": ("/invoices/{id}", "status"),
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
        e = self.ledger.get(entry_id) if isinstance(entry_id, int) and not isinstance(entry_id, bool) else None
        if e is None:
            raise UndoRefused("not_in_ledger", "That action was not created by this assistant, so it cannot be undone from here.")
        if e.user != user:
            raise UndoRefused("other_user", "That action was made by someone else.")
        if e.undone_at is not None:
            raise UndoRefused("already_undone", "That action was already undone.")
        if self.clock() - e.created_at > self.window:
            raise UndoRefused("expired", f"The undo window of {int(self.window.total_seconds() // 60)} minutes has passed.")
        if e.record_type not in UNDOABLE:
            raise UndoRefused("unsupported_type", f"Undo is not available for {e.record_type}.")
        path, draft_rule = UNDOABLE[e.record_type]
        url = path.format(id=e.record_id)
        client = self.client_for(user)                       # the speaking user's own key: Dolibarr re-checks rights
        try:
            rec = client.get(url)
        except DolibarrError as err:
            raise UndoRefused("lookup_failed", f"Could not read the record: {err}") from err
        if rec is None:
            self.ledger.mark_undone(e.entry_id, self.clock())
            raise UndoRefused("already_gone", "That record no longer exists.")
        if draft_rule and _status(rec) != 0:
            raise UndoRefused("not_draft", "That record is no longer a draft, so it cannot be undone here. Use the normal Dolibarr screen.")
        client.request("DELETE", url)
        self.ledger.mark_undone(e.entry_id, self.clock())
        return f"Undid {e.tool} ({e.record_type} {e.record_id})."

    def undo_last(self, user: str) -> str:
        e = self.ledger.last_for(user)
        if e is None:
            raise UndoRefused("nothing_to_undo", "There is nothing to undo.")
        return self.undo(user, e.entry_id)
