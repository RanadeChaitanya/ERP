"""Deny by default. Phase B version: only enabled R0 tools, allowed for a voice role, with every required right, may run.
Phase D replaces this with the full ordered gate (confirmation, limits, sequence guard)."""

from __future__ import annotations

from dataclasses import dataclass

from ..registry.models import RiskClass
from ..registry.registry import Registry
from ..registry.roles import allowed


@dataclass(frozen=True)
class Decision:
    allow: bool
    reason: str  # code for logs and audit
    message: str = ""  # for the person


def check(reg: Registry, tool: str, roles: tuple[str, ...], rights: frozenset[str]) -> Decision:
    if tool not in reg or not reg.get(tool).code.enabled:
        return Decision(False, "not_registered", "I can't do that by voice. Please use the normal Dolibarr screen.")
    code = reg.get(tool).code
    if not any(allowed(role, tool) for role in roles):
        return Decision(False, "role", "Your role does not allow that.")
    if not set(code.required_rights) <= rights:
        return Decision(False, "rights", "You do not have the Dolibarr permission for that.")
    if code.risk_class is not RiskClass.R0:
        return Decision(False, "writes_not_built", "Changes by voice are not available yet. Please use the normal Dolibarr screen.")
    return Decision(True, "read")
