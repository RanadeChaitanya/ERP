"""Cleans the utterance and builds what the model is given: section picker first, then the registry's assembler."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import replace
from datetime import date

from ..registry.assemble import Assembled, Candidate, Turn, User, assemble
from ..registry.picker import Pick
from ..registry.registry import Registry
from . import guide


def normalise(text: str) -> str:
    cleaned = "".join(" " if unicodedata.category(ch).startswith("C") else ch for ch in unicodedata.normalize("NFC", text))
    return re.sub(r"\s+", " ", cleaned).strip()


def build(reg: Registry, text: str, name: str, roles: tuple[str, ...], history: list[Turn], candidates: list[Candidate], sections: Pick | None = None, disabled: list[str] | tuple = (), extra: str = "") -> Assembled:
    ctx = assemble(text, User(name, roles), history, candidates, today=date.today(), reg=reg, sections=sections)
    system = re.sub(r"\b(?:callable|planned):(\w+)", lambda m: "switched off here" if m.group(1) in disabled else m.group(0), ctx.system)
    tools = [t for t in ctx.tools if t["function"]["name"] not in disabled]
    names = [n for n in ctx.tool_names if n not in disabled]
    return replace(ctx, system=system + "\n\n" + guide.reference(reg, names) + (("\n\n" + extra) if extra else ""), tools=tools, tool_names=names)
