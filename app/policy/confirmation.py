"""Propose, confirm, cancel, undo. A write leaves this module only after the person who asked for it said yes to
exactly that proposal, in the same session, before it expired, and the gate still agrees on fresh data."""

from __future__ import annotations

import hashlib
import json
import logging
import re
import secrets
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass, field, replace

from ..audit.store import AuditLog
from ..config import Settings
from ..dolibarr.client import DolibarrClient
from ..dolibarr.errors import DolibarrError, Forbidden
from ..handlers import writes
from ..registry.registry import load_registry
from ..security.sessions import Session
from ..undo.handler import UndoHandler, UndoRefused
from ..undo.ledger import Ledger
from . import challenge, gate, idempotency, preview
from .execute import CREATES, execute
from .limits import Limits
from .rights import RightsCache

log = logging.getLogger("actions")

GONE = "That confirmation is no longer valid. Nothing was done. Please ask again."
LOCK_SECONDS = 900

# One Confirm covers the whole request. After that first click, a later step runs on its own only when it can be
# put right afterwards: every R1 tool (each has an undo), plus these R2 ones that move no money, delete nothing and
# send nothing. Anything not listed here (payments, stock, bank, deletes, merges, validating an invoice, which
# cannot be removed again) still shows its own Confirm button. A tool added later asks until someone lists it.
FOLLOWS_ON = frozenset({
    "validate_quote", "close_quote", "validate_order", "close_order", "create_invoice_from_order", "create_pdf",
    "set_delivery_date", "set_sales_rep", "assign_contact", "update_product", "create_warehouse", "update_warehouse",
})


@dataclass(frozen=True)
class Reply:
    kind: str  # clarify | confirm | done | blocked | error
    screen: str
    spoken: str
    choices: list[str] = field(default_factory=list)
    token: str | None = None
    sensitive: bool = False
    challenge: str | None = None
    link: str = ""  # the Dolibarr page of the record just changed, for the panel's Open button


PAGES = {"/orders": "/commande/card.php?id={}", "/proposals": "/comm/propal/card.php?id={}", "/invoices": "/compta/facture/card.php?id={}",
         "/thirdparties": "/societe/card.php?socid={}", "/products": "/product/card.php?id={}", "/contacts": "/contact/card.php?id={}",
         "/agendaevents": "/comm/action/card.php?id={}", "/warehouses": "/product/stock/card.php?id={}",
         "/bankaccounts": "/compta/bank/card.php?id={}", "/supplierorders": "/fourn/commande/card.php?id={}"}


def _page_of(prepared, outcome) -> str:
    """Where in Dolibarr to look at what was just done: its own record page, never a deleted one."""
    if prepared.open:
        return prepared.open
    if prepared.method == "DELETE":
        return ""
    if prepared.tool in CREATES:
        resource, rid = CREATES[prepared.tool][1], outcome.record_id
    else:
        m = re.match(r"(/[a-z]+)/(\d+)", prepared.path)
        resource, rid = m.groups() if m else ("", "")
    return PAGES[resource].format(rid) if resource in PAGES and str(rid).isdigit() else ""


def _reply(kind: str, text: str, choices: list[str] | None = None) -> Reply:
    return Reply(kind, text, text, choices or [])


@dataclass
class Pending:
    token: str
    user_id: str
    session_id: str
    tool: str
    args: dict
    text: str  # the preview as shown
    fingerprint: str
    risk: str
    release_id: str
    created: float
    expires: float
    code: str | None = None
    attempts: int = 0
    needs_approval: bool = False
    approval_code: str | None = None
    approved_by: str | None = None
    value: float = 0.0
    approves: str | None = None  # set on the approver's card: the token being approved
    warned: bool = False  # the preview carries a warning, so the person has to see it before it happens


class _Recording:
    """Keeps what prepare() read, so a change to any of those records between preview and yes is noticed."""

    def __init__(self, client: DolibarrClient):
        self._client, self.seen = client, []

    def get(self, path: str, **params):
        out = self._client.get(path, **params)
        if not path.startswith("/users"):  # the user's own record changes on every sign-in
            self.seen.append([path, params, out])
        return out

    def __getattr__(self, name):
        return getattr(self._client, name)


def _fingerprint(p: writes.Prepared, seen: list) -> str:
    return hashlib.sha256(json.dumps([p.tool, p.preview, p.warnings, seen], sort_keys=True, default=str).encode()).hexdigest()


def _same_as(tool: str, args: dict, prepared: writes.Prepared) -> str:
    """What makes two changes "the same one again": what was asked AND which record it lands on. The words alone are
    not enough, because "validate that quote" reads the same for two different quotes."""
    return idempotency.args_hash(tool, {"asked": args, "on": prepared.path})


class Actions:
    def __init__(self, settings: Settings, clock: Callable[[], float] = time.monotonic, audit: AuditLog | None = None):
        self.s, self._clock, self.audit = settings, clock, audit
        self.registry = load_registry()
        settings.action_store_path.parent.mkdir(parents=True, exist_ok=True)
        self.ledger = Ledger(settings.action_store_path)
        self.executed = idempotency.Executed(settings.action_store_path)
        self.limits = Limits(LOCK_SECONDS, clock)
        self.rights = RightsCache()
        self.recent: dict[str, dict[str, str]] = {}  # per session: resource path -> id of the last order, quote or invoice it made or changed
        self.pending: dict[str, Pending] = {}  # one per session; lost on restart, which confirms nothing
        self._lock = threading.RLock()  # shortcut: one write at a time for the whole service; per-user locks if that is ever slow

    # ---- proposing

    def _evaluate(self, session: Session, client: DolibarrClient, tool: str, args: dict, write_calls: int) -> tuple[gate.Decision, str]:
        recording = _Recording(client)
        prepared: list[writes.Prepared] = []

        def prepare() -> writes.Prepared:
            prepared.append(writes.prepare(recording, tool, args))
            return prepared[0]

        usage = self.limits.usage(session.user_id, session.session_id)
        rights = self.rights.get(session.user_id, client)
        decision = gate.evaluate(self.registry, tool, args, roles=session.roles, rights=rights, settings=self.s, usage=usage, prepare=prepare, write_calls=write_calls)
        log.info("gate", extra={"fields": {"tool": tool, "verdict": decision.verdict, "reason": decision.reason}})
        return decision, _fingerprint(prepared[0], recording.seen) if prepared else ""

    def propose(self, session: Session, client: DolibarrClient, tool: str, args: dict, write_calls: int = 1) -> Reply:
        with self._lock:
            self.pending.pop(session.session_id, None)  # a new proposal ends the old one: a late yes cannot hit this one
            try:
                decision, fingerprint = self._evaluate(session, client, tool, args, write_calls)
            except DolibarrError as e:
                return _reply("error", e.user_message)
            if decision.verdict == "invalid":
                return _reply("clarify", decision.message, decision.choices)
            if decision.verdict == "blocked" or decision.prepared is None:
                return _reply("blocked", decision.message)
            prepared = decision.prepared
            strong = decision.verdict == "needs_strong_confirmation" and self.s.confirm_code_required
            ago = self.executed.minutes_since_same(session.user_id, _same_as(tool, args, prepared), self.s.duplicate_window_minutes)
            extra = [] if ago is None else [f"You did exactly this {ago} minute(s) ago. Confirm only if you want it again."]
            if decision.needs_approval:
                extra.append("This is above your limit, so a second person must approve it.")
            now = self._clock()
            pending = Pending(
                token=secrets.token_urlsafe(24),
                user_id=session.user_id,
                session_id=session.session_id,
                tool=tool,
                args=args,
                text=preview.screen(prepared, extra, strong),
                fingerprint=fingerprint,
                risk=self.registry.get(tool).code.risk_class.value,
                release_id=self.s.active_release_id,
                created=now,
                expires=now + self.s.confirm_ttl_seconds,
                code=challenge.new_code() if strong else None,
                needs_approval=decision.needs_approval,
                value=prepared.value,
                warned=bool(prepared.warnings or extra),
            )
            self.pending[session.session_id] = pending
            return self._card(pending, pending.text, preview.spoken(prepared, extra, strong))

    def _card(self, p: Pending, text: str, spoken: str | None = None) -> Reply:
        return Reply("confirm", text, spoken or text, token=p.token, sensitive=p.code is not None, challenge=p.code)

    def may_follow(self, session_id: str, token: str) -> bool:
        """May this waiting step run on the person's earlier click? No if it is risky, needs a code or a second
        person, or has a warning (which includes "you did exactly this a moment ago", so a repeat cannot run away)."""
        p = self.pending.get(session_id)
        if p is None or p.token != token or p.code is not None or p.needs_approval or p.warned:
            return False
        return p.risk == "R1" or p.tool in FOLLOWS_ON

    # ---- answering

    def _take(self, session: Session, token: str) -> Pending | None:
        p = self.pending.get(session.session_id)
        if p is None or not secrets.compare_digest(p.token.encode(), token.encode()) or p.user_id != session.user_id:
            return None
        if self._clock() >= p.expires:
            del self.pending[session.session_id]
            return None
        return p

    def cancel(self, session: Session, token: str) -> Reply:
        with self._lock:
            if self._take(session, token):
                del self.pending[session.session_id]
            return _reply("done", "Cancelled. Nothing was changed.")

    # The order of checks below matters: an already answered token returns the old answer (a double click cannot make a
    # second record); then the token, the code and the approver; then the gate runs AGAIN on fresh data, and if the
    # records changed since the preview was shown, nothing is done.
    def confirm(self, session: Session, client: DolibarrClient, token: str, code: str | None = None) -> Reply:
        client.recent = self.recent.setdefault(session.session_id, {})  # the check before doing it resolves "that quote" again
        with self._lock:
            key = idempotency.key_for(token)
            if (stored := self.executed.replay(key, session.user_id, session.session_id)) is not None:
                return _reply("done", stored)
            p = self._take(session, token)
            if p is None:
                return _reply("blocked", GONE)
            if p.code is not None and not challenge.matches(p.code, code):
                p.attempts += 1
                if p.attempts >= self.s.challenge_max_attempts:
                    del self.pending[session.session_id]
                    self.limits.lock_sensitive(session.user_id)
                    log.warning("guardrail", extra={"fields": {"kind": "wrong_codes", "tool": p.tool}})
                    return _reply("blocked", "Too many wrong codes. Nothing was done, and sensitive actions are locked for a while.")
                return self._card(p, f"{p.text}\nThat code was not right. Nothing was done.")
            if p.approves:
                return self._approve(session, p)
            if p.needs_approval and p.approved_by is None:
                p.approval_code = p.approval_code or f"{secrets.randbelow(900000) + 100000}"
                ask = f"Waiting: ask an accountant or admin to type: approve {p.approval_code}\nThen press Confirm again."
                return self._card(p, f"{p.text}\n{ask}")
            del self.pending[session.session_id]  # used once, whatever happens next
            try:
                decision, fingerprint = self._evaluate(session, client, p.tool, p.args, 1)
            except DolibarrError as e:
                return _reply("error", f"{e.user_message} Nothing was done.")
            if decision.prepared is None or not decision.verdict.startswith("needs_"):
                return _reply("blocked", f"{decision.message} Nothing was done.")
            if fingerprint != p.fingerprint or (decision.needs_approval and not p.needs_approval):
                return _reply("blocked", "Something changed since the preview. Nothing was done. Please ask again.")
            return self._run(session, client, p, decision.prepared, key)

    def _note(self, session: Session, kind: str, **detail) -> None:
        if self.audit:
            self.audit.append(kind, session.user_id, session.login, **detail)

    def _run(self, session: Session, client: DolibarrClient, p: Pending, prepared: writes.Prepared, key: str) -> Reply:
        # written before the change: if the trail cannot be written, nothing is changed
        self._note(session, "writing", tool=p.tool, args=p.args, preview=prepared.preview, approved_by=p.approved_by)
        outcome = execute(client, prepared)
        self._note(session, "written", tool=p.tool, ok=outcome.ok, unknown=outcome.unknown, record_type=outcome.record_type,
                   record_id=outcome.record_id, message=outcome.message)
        fields = {"tool": p.tool, "ok": outcome.ok, "unknown": outcome.unknown, "record_type": outcome.record_type, "record_id": outcome.record_id}
        log.info("write", extra={"fields": fields | {"release_id": p.release_id, "approved_by": p.approved_by}})
        if not (outcome.ok or outcome.unknown):
            return _reply("error", outcome.message)
        self.limits.wrote(session.user_id, session.session_id, p.value if p.code else 0.0)
        self._remember(session.session_id, prepared, outcome)
        entry = None
        if outcome.ok:
            entry = self.ledger.add(outcome.record_type, outcome.record_id, session.user_id, p.tool, key, restore=outcome.restore)
        self.executed.add(key, session.user_id, session.session_id, _same_as(p.tool, p.args, prepared), outcome.message, entry)
        done = _reply("done" if outcome.ok else "error", outcome.message)
        return replace(done, link=_page_of(prepared, outcome)) if outcome.ok else done

    def _remember(self, session_id: str, prepared: writes.Prepared, outcome) -> None:
        if prepared.tool in CREATES:
            found = (CREATES[prepared.tool][1], outcome.record_id)
        else:
            match = re.match(r"(/[a-z]+)/(\d+)", prepared.path)
            found = match.groups() if match else None
        if found and found[0] in ("/orders", "/proposals", "/invoices"):
            self.recent.setdefault(session_id, {})[found[0]] = found[1]

    # ---- second approver

    def review(self, session: Session, client: DolibarrClient, approval_code: str) -> Reply:
        """Show the second person what they are approving; their own confirm, with a code, approves it."""
        with self._lock:
            waiting = (p for p in self.pending.values() if p.approval_code == approval_code and self._clock() < p.expires)
            target = next(waiting, None)
            if target is None:
                return _reply("blocked", "There is nothing waiting with that number.")
            if target.user_id == session.user_id:
                return _reply("blocked", "A different person has to approve this.")
            cap = gate.value_cap(self.s, tuple(r for r in session.roles if r in gate.APPROVER_ROLES))
            rights = self.rights.get(session.user_id, client)
            need = gate.required_rights(self.registry, target.tool, target.args, self.s.dolibarr_advanced_perms)
            if cap < target.value or rights is None or not need <= rights:
                return _reply("blocked", "You cannot approve an action of that size.")
            card = Pending(
                secrets.token_urlsafe(24),
                session.user_id,
                session.session_id,
                target.tool,
                target.args,
                f"Approve for another user:\n{target.text}",
                "",
                target.risk,
                target.release_id,
                self._clock(),
                target.expires,
                code=challenge.new_code() if self.s.confirm_code_required else None,
                approves=target.token,
            )
            self.pending[session.session_id] = card
            return self._card(card, card.text)

    def _approve(self, session: Session, card: Pending) -> Reply:
        del self.pending[session.session_id]
        target = next((p for p in self.pending.values() if p.token == card.approves and self._clock() < p.expires), None)
        if target is None:
            return _reply("blocked", GONE)
        target.approved_by = session.user_id
        log.info("approved", extra={"fields": {"tool": target.tool, "approved_by": session.user_id, "asked_by": target.user_id}})
        return _reply("done", "Approved. The person who asked can now press Confirm.")

    # ---- undo and session end

    def undo(self, session: Session, client: DolibarrClient) -> Reply:
        with self._lock:
            self.pending.pop(session.session_id, None)
            handler = UndoHandler(self.ledger, lambda _: client, window_minutes=self.s.undo_window_minutes)
            try:
                return _reply("done", handler.undo_last(session.user_id))
            except UndoRefused as e:
                return _reply("blocked", str(e))
            except DolibarrError as e:
                hint = " Undoing needs the permission to delete that kind of record." if isinstance(e, Forbidden) else ""
                return _reply("error", f"{e.user_message} Nothing was undone, so the record is still there.{hint}")

    def forget(self, session_id: str) -> None:
        with self._lock:
            self.recent.pop(session_id, None)
            self.pending.pop(session_id, None)
