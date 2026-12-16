"""Cleans the utterance and builds what the model is given: section picker first, then the registry's assembler."""

from __future__ import annotations

import re
import unicodedata
from datetime import date

from ..registry.assemble import Assembled, Candidate, Turn, User, assemble
from ..registry.picker import Pick
from ..registry.registry import Registry


def normalise(text: str) -> str:
    cleaned = "".join(" " if unicodedata.category(ch).startswith("C") else ch for ch in unicodedata.normalize("NFC", text))
    return re.sub(r"\s+", " ", cleaned).strip()


def build(reg: Registry, text: str, name: str, roles: tuple[str, ...], history: list[Turn], candidates: list[Candidate], sections: Pick | None = None) -> Assembled:
    return assemble(text, User(name, roles), history, candidates, today=date.today(), reg=reg, sections=sections)
