"""Voice roles from Dolibarr groups AND rights. Roles only narrow: Dolibarr still enforces every right itself."""

from __future__ import annotations

import json
from pathlib import Path

from ..dolibarr.mappers import Identity

ROLES = ("sales", "warehouse", "accountant", "admin", "release_manager", "auditor")


def load_role_map(path: Path) -> dict:
    data = json.loads(path.read_text(encoding="utf-8"))
    unknown = set(data["groups"].values()) - set(ROLES)
    if unknown:
        raise ValueError(f"{path}: unknown voice roles {sorted(unknown)}")
    return data


def voice_roles(who: Identity, role_map: dict) -> tuple[str, ...]:
    granted = set()
    for group in who.groups:
        role = role_map["groups"].get(group)
        if role is None:
            continue
        needed = role_map["requires_any_right"].get(role)
        if needed is None:  # a role with no rule is not granted: deny by default
            continue
        if not needed or who.rights & set(needed):
            granted.add(role)
    return tuple(sorted(granted))
