"""Tool registry: register, look up, list, and validate the registry itself on load. Deny by default."""
from __future__ import annotations

import re

from .map.classify import blocked_reason
from .models import RiskClass, Tool

# Names a policy gate must implement before the tool can be enabled. Kept here so a typo fails on load.
KNOWN_VALIDATORS = {
    "customer_active", "product_exists", "qty_positive", "stock_warning", "date_not_past", "order_is_draft",
    "order_is_validated", "invoice_is_unpaid", "amount_not_above_balance", "record_exists", "note_not_empty",
}
ALLOWED_SCHEMA_TYPES = {"string", "number", "integer", "boolean", "array", "object"}
ID_NAME = re.compile(r"(^|_)id$|^id(_|$)|_ids?$")  # the model must never be asked for database ids
MAX_DESCRIPTION_CHARS = 320


class RegistryError(Exception):
    pass


def _check_schema(tool: Tool) -> list[str]:
    errs, s = [], tool.model_view.arguments

    def walk(node: dict, path: str, is_root: bool = False) -> None:
        t = node.get("type")
        if t not in ALLOWED_SCHEMA_TYPES:
            errs.append(f"{path}: type {t!r} is not allowed")
        if t == "object":
            props = node.get("properties", {})
            if node.get("additionalProperties") is not False:
                errs.append(f"{path}: object must set additionalProperties false")
            for k, v in props.items():
                if ID_NAME.search(k):
                    errs.append(f"{path}.{k}: arguments must be plain-language values, not ids")
                if not v.get("description"):
                    errs.append(f"{path}.{k}: missing description")
                if "enum" not in v and not v.get("examples") and v.get("type") not in ("array", "object"):
                    errs.append(f"{path}.{k}: missing example")
                walk(v, f"{path}.{k}")
            for r in node.get("required", []):
                if r not in props:
                    errs.append(f"{path}: required field {r!r} is not defined")
        if t == "array":
            walk(node.get("items", {}), f"{path}[]")

    if s.get("type") != "object":
        errs.append("arguments must be a JSON Schema object")
    else:
        walk(s, "arguments", True)
    return errs


def validate_tool(tool: Tool) -> list[str]:
    """Return a list of problems. Empty means the tool is acceptable."""
    mv, c, errs = tool.model_view, tool.code, []
    if not mv.description.strip():
        errs.append("missing description")
    if len(mv.description) > MAX_DESCRIPTION_CHARS:
        errs.append(f"description longer than {MAX_DESCRIPTION_CHARS} characters")
    if not re.search(r"\b(Do not|Not for)\b", mv.description):
        errs.append("description must say when NOT to use the tool")
    errs += _check_schema(tool)
    if c.risk_class is RiskClass.R3:
        errs.append("R3 cannot be registered")
    for ep in [c.dolibarr_endpoint, *c.supporting_endpoints]:
        if ep.method == "DELETE" and c.risk_class is not RiskClass.R2:
            errs.append(f"endpoint {ep.key} is blocked: deletes need the on-screen code")
        why = blocked_reason(ep.method, ep.path)
        if why:
            errs.append(f"endpoint {ep.key} is blocked: {why}")
    unknown = set(c.validators) - KNOWN_VALIDATORS
    if unknown:
        errs.append(f"unknown validators {sorted(unknown)}")
    props = set(mv.arguments.get("properties", {}))
    for r in c.resolvers:
        if r.argument.split("[]")[0].split(".")[0] not in props:
            errs.append(f"resolver for {r.argument!r} points at an argument the model does not have")
    if c.risk_class is not RiskClass.R0 and c.undo_recipe is None and c.risk_class is RiskClass.R1:
        errs.append("R1 tools need an undo_recipe")
    return errs


class Registry:
    def __init__(self) -> None:
        self._tools: dict[str, Tool] = {}

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise RegistryError(f"duplicate tool {tool.name}")
        problems = validate_tool(tool)
        if problems:
            raise RegistryError(f"{tool.name}: " + "; ".join(problems))
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool:
        try:
            return self._tools[name]
        except KeyError:
            raise RegistryError(f"{name!r} is not a registered tool") from None  # deny by default

    def list(self, *, callable_only: bool = False) -> list[Tool]:
        return [t for t in self._tools.values() if not callable_only or (t.code.enabled and t.code.status == "callable")]

    def __contains__(self, name: str) -> bool:
        return name in self._tools

    def __len__(self) -> int:
        return len(self._tools)


def load_registry() -> Registry:
    """Build the registry from the tool files. Fails loudly on the first bad tool."""
    from .tools import ALL_TOOLS

    reg = Registry()
    for t in ALL_TOOLS:
        reg.register(t)
    _check_overlap(reg)
    return reg


def _words(text: str) -> set[str]:
    stop = {"a", "an", "the", "to", "of", "or", "and", "for", "do", "not", "use", "is", "in", "on", "it", "that", "this", "you", "by", "with", "when", "from", "their", "its", "one", "any"}
    return {w for w in re.findall(r"[a-z]+", text.lower()) if w not in stop}


def _check_overlap(reg: Registry, limit: float = 0.5) -> None:
    """Two tools with near-identical descriptions cause wrong picks, so reject them on load."""
    tools = reg.list()
    for i, a in enumerate(tools):
        for b in tools[i + 1:]:
            wa, wb = _words(a.model_view.description), _words(b.model_view.description)
            sim = len(wa & wb) / max(1, len(wa | wb))
            if sim > limit:
                raise RegistryError(f"descriptions of {a.name} and {b.name} overlap too much ({sim:.2f})")
