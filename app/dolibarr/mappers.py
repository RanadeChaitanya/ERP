"""Dolibarr JSON -> small typed models. Only the fields listed here ever leave the client layer."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel


class Identity(BaseModel):
    """The signed-in user, from GET /users/info (which returns ~130 fields, including password hash and salary)."""

    user_id: str
    login: str
    display_name: str
    is_admin: bool
    rights: frozenset[str]  # "module.perm" or "module.perm.subperm"
    groups: tuple[str, ...]


class ThirdParty(BaseModel):
    id: str
    name: str
    town: str = ""


class Product(BaseModel):
    id: str
    ref: str
    label: str
    price: float = 0


class Document(BaseModel):
    """An order, quote or invoice header."""

    id: str
    ref: str
    socid: str
    status: int
    total: float


def _flatten(node: Any, prefix: str = "") -> set[str]:
    if not isinstance(node, dict):
        return {prefix} if prefix and str(node) == "1" else set()
    out: set[str] = set()
    for key, value in node.items():
        out |= _flatten(value, f"{prefix}.{key}" if prefix else key)
    return out


def identity(d: dict) -> Identity:
    groups = d.get("user_group_list") or []
    groups = groups.values() if isinstance(groups, dict) else groups
    name = " ".join(x for x in (d.get("firstname"), d.get("lastname")) if x).strip()
    return Identity(
        user_id=str(d["id"]),
        login=d["login"],
        display_name=name or d["login"],
        is_admin=str(d.get("admin")) == "1",
        rights=frozenset(_flatten(d.get("rights") or {})),
        groups=tuple(sorted(g["name"] for g in groups if g.get("name"))),
    )


def third_party(d: dict) -> ThirdParty:
    return ThirdParty(id=str(d["id"]), name=d["name"], town=d.get("town") or "")


def product(d: dict) -> Product:
    return Product(id=str(d["id"]), ref=d["ref"], label=d["label"], price=float(d.get("price") or 0))


def document(d: dict) -> Document:
    return Document(id=str(d["id"]), ref=d["ref"], socid=str(d["socid"]), status=int(d.get("status", d.get("statut"))), total=float(d.get("total_ttc") or 0))
