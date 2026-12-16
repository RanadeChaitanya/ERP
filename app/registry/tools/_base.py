"""Small helpers so tool files stay short and every field is declared the same way."""
from __future__ import annotations

from typing import Any

from ..models import CodeOnlyConfig, Endpoint, ModelView, Resolver, Tool, UndoRecipe


def ep(method: str, path: str) -> Endpoint:
    return Endpoint(method=method, path=path)


def s(description: str, example: Any, **extra: Any) -> dict:
    return {"type": "string", "description": description, "examples": [example], **extra}


def n(description: str, example: Any, kind: str = "number", **extra: Any) -> dict:
    return {"type": kind, "description": description, "examples": [example], **extra}


def b(description: str) -> dict:
    return {"type": "boolean", "description": description, "examples": [False]}


def enum(description: str, values: list[str]) -> dict:
    return {"type": "string", "description": description, "enum": values}


def obj(props: dict[str, dict], required: list[str] | None = None) -> dict:
    return {"type": "object", "properties": props, "required": required or [], "additionalProperties": False}


def lines_arg(what: str) -> dict:
    item = obj({"product": s("Product name, reference or item number as the person said it", "item 42"),
                "quantity": n("How many units", 10, "integer", minimum=1)}, ["product", "quantity"])
    return {"type": "array", "description": what, "items": item, "minItems": 1}


def tool(name: str, description: str, arguments: dict, **code: Any) -> Tool:
    return Tool(model_view=ModelView(name=name, description=description, arguments=arguments), code=CodeOnlyConfig(**code))


CUSTOMER = lambda arg="customer_name": Resolver(  # noqa: E731
    argument=arg, resource="thirdparties", endpoint=ep("GET", "/thirdparties"),
    match_on=["nom", "name_alias"], yields="socid")
SUPPLIER = lambda arg="supplier_name": Resolver(  # noqa: E731
    argument=arg, resource="thirdparties", endpoint=ep("GET", "/thirdparties"),
    match_on=["nom", "name_alias"], yields="socid")
PRODUCT = lambda arg="product": Resolver(  # noqa: E731
    argument=arg, resource="products", endpoint=ep("GET", "/products"),
    match_on=["ref", "label", "barcode"], yields="fk_product")


def reads(**kw: Any) -> dict:
    """Defaults shared by the R0 tools that are live in Phase 1."""
    return {"risk_class": "R0", "idempotent": True, "enabled": True, "introduced_in_phase": 1, "status": "callable", **kw}


def drafts(**kw: Any) -> dict:
    """Defaults for R1 tools: registered but not wired up until Phase 2."""
    return {"risk_class": "R1", "idempotent": False, "enabled": False, "introduced_in_phase": 2, "status": "planned", **kw}


def sensitive(**kw: Any) -> dict:
    """Defaults for R2 tools: registered but not wired up until Phase 3."""
    return {"risk_class": "R2", "idempotent": False, "enabled": False, "introduced_in_phase": 3, "status": "planned", **kw}


__all__ = ["ep", "s", "n", "b", "enum", "obj", "lines_arg", "tool", "CUSTOMER", "SUPPLIER", "PRODUCT", "reads", "drafts", "sensitive", "UndoRecipe"]
