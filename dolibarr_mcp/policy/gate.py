"""The one place that says yes or no. Deny by default, fixed order, no side effects of its own:

1 registered, enabled, allowed for a role   2 arguments match the schema   3 every name resolves to one record
4 Dolibarr rights, including extra ones     5 validators                   6 limits
7 sequence guard                            8 risk class, from the registry only

Steps 3 and 5 are the write handler's prepare(), which only reads; it is passed in and called at its place in the order.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Literal

from ..config import Settings
from ..handlers.writes import NeedsAnswer, Prepared, Refused
from ..llm.adapter import ToolCall
from ..llm.structured import schema_error
from ..registry.models import RiskClass
from ..registry.payments import PaymentConfigError
from ..registry.registry import Registry
from ..registry.roles import allowed
from . import sequence_guard
from .limits import Usage

Verdict = Literal["allow_read", "needs_confirmation", "needs_strong_confirmation", "blocked", "invalid"]
NOTE_RIGHTS = {"order": "commande.creer", "quote": "propal.creer", "invoice": "facture.creer"}
APPROVER_ROLES = ("accountant", "admin")
# tools whose right depends on the kind of record
RECORD_RIGHTS = {
    "add_note_to_record": NOTE_RIGHTS,
    "add_line": NOTE_RIGHTS,
    "change_line": NOTE_RIGHTS,
    "remove_line": NOTE_RIGHTS,
    "create_pdf": NOTE_RIGHTS,
    "set_to_draft": NOTE_RIGHTS,
    "search_records": {"customers": "societe.lire", "contacts": "societe.contact.lire", "products": "produit.lire", "quotes": "propal.lire",
                       "orders": "commande.lire", "invoices": "facture.lire"},
    "write_report": {"customer": "societe.lire", "sales": "facture.lire", "receivables": "facture.lire", "orders": "commande.lire"},
    "delete_record": {"order": "commande.supprimer", "quote": "propal.supprimer", "invoice": "facture.supprimer",
                      "contact": "societe.contact.supprimer", "calendar entry": "agenda.myactions.delete", "customer": "societe.supprimer", "product": "produit.supprimer"},
}


@dataclass(frozen=True)
class Decision:
    verdict: Verdict
    reason: str  # code for logs and audit
    message: str = ""  # for the person
    prepared: Prepared | None = None
    choices: list[str] = field(default_factory=list)
    needs_approval: bool = False


def required_rights(reg: Registry, tool: str, args: dict, advanced_perms: bool) -> set[str]:
    code = reg.get(tool).code
    need = set(code.required_rights)
    if advanced_perms:  # without it Dolibarr never grants these, and its own screen does not ask for them
        need |= set(code.extra_required_rights)
    if tool in RECORD_RIGHTS:
        need = {RECORD_RIGHTS[tool].get(args.get("record_type") or args.get("subject"), "nothing.can")}
    return need


def value_cap(settings: Settings, roles: tuple[str, ...]) -> float:
    return max((settings.r2_value_caps.get(r, 0) for r in roles), default=0)


def _no(reason: str, message: str) -> Decision:
    return Decision("blocked", reason, message)


def evaluate(
    reg: Registry,
    tool: str,
    args: dict,
    *,
    roles: tuple[str, ...],
    rights: frozenset[str] | None,
    settings: Settings,
    usage: Usage | None = None,
    prepare: Callable[[], Prepared] | None = None,
    write_calls: int = 1,
) -> Decision:
    if tool in settings.disabled_tools or tool not in reg or not reg.get(tool).code.enabled or reg.get(tool).code.status != "callable":
        return _no("not_registered", "I can't do that through this assistant. Please use the normal Dolibarr screen.")
    if not any(allowed(role, tool) for role in roles):
        return _no("role", "Your role does not allow that.")
    code = reg.get(tool).code
    schema = [{"function": {"name": tool, "parameters": reg.get(tool).model_view.arguments}}]
    if problem := schema_error(ToolCall(tool, args), schema):
        return Decision("invalid", "schema", f"That request was incomplete: {problem}")

    write = code.risk_class is not RiskClass.R0
    prepared = None
    if write:
        if prepare is None:
            return _no("writes_not_built", "Changes through this assistant are not available yet. Please use the normal Dolibarr screen.")
        try:
            prepared = prepare()
        except NeedsAnswer as q:
            return Decision("invalid", "unresolved", str(q), choices=q.choices)
        except Refused as e:
            return _no("validator", str(e))
        except PaymentConfigError:
            return _no("payment_config", "Payment methods are not set up correctly. Please use the normal Dolibarr screen.")

    if rights is None:
        return _no("rights_unknown", "I could not check your Dolibarr permissions, so I did nothing.")
    if not required_rights(reg, tool, args, settings.dolibarr_advanced_perms) <= rights:
        return _no("rights", "You do not have the Dolibarr permission for that.")
    if not write:
        return Decision("allow_read", "read")

    sensitive = code.risk_class is RiskClass.R2
    usage = usage or Usage()
    per_command = settings.r2_max_records_per_command if sensitive else settings.r1_max_records_per_command
    if write_calls > per_command:
        return _no("too_many_records", f"That changes too many records at once. Ask for {per_command} at a time.")
    if usage.last_minute >= settings.writes_per_minute:
        return _no("writes_per_minute", "That is a lot of changes in one minute. Wait a moment and ask again.")
    if usage.session_writes >= settings.writes_per_session:
        return _no("writes_per_session", "You reached the number of changes allowed in one session.")
    if sensitive and usage.r2_locked:
        return _no("locked", "Sensitive actions are locked for a while after too many wrong codes.")
    if sensitive and usage.session_r2_value + prepared.value > settings.r2_session_value_cap:
        return _no("session_value", "That would pass the total value allowed through this assistant in one session.")
    if reason := sequence_guard.check(tool, args):
        return _no("sequence", reason)

    if not sensitive:
        return Decision("needs_confirmation", "write", prepared=prepared)
    over = prepared.value > value_cap(settings, roles)
    return Decision("needs_strong_confirmation", "over_cap" if over else "sensitive", prepared=prepared, needs_approval=over)
