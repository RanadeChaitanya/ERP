"""What leaves the registry. The model-facing list carries ONLY name, description and arguments."""
from __future__ import annotations

from pathlib import Path

from .map.chains import CHAINS
from .map.generate import OUT
from .registry import Registry


def model_tools(reg: Registry, *, include_planned: bool = False) -> list[dict]:
    """Function-calling format. include_planned is for planning evaluation only: planned tools cannot execute."""
    out = []
    for t in reg.list():
        live = t.code.enabled and t.code.status == "callable"
        if live or include_planned:
            mv = t.model_view
            out.append({"type": "function", "function": {"name": mv.name, "description": mv.description, "parameters": mv.arguments}})
    return out


def chain_line(c) -> str:
    steps = " -> ".join(s.tool for s in c.steps)
    return f"- {c.name}: {c.when}. {steps}. Confirm: {c.confirm}. None found: {c.on_none} Several: {c.on_many}"


def chains_text() -> str:
    lines = ["KNOWN CHAINS (planning guidance only; every step is checked on its own and every write is confirmed on its own):"]
    for c in CHAINS:
        lines.append(chain_line(c))
    return "\n".join(lines)


def index_text(sections: list[str] | None = None) -> str:
    """Overview always; named sections on demand; None means the whole index."""
    if sections is None:
        return (OUT / "index_full.txt").read_text(encoding="utf-8") + "\n\n" + chains_text()
    parts = [(OUT / "overview.txt").read_text(encoding="utf-8")]
    parts += [(OUT / "sections" / f"{s}.txt").read_text(encoding="utf-8") for s in sections]
    return "\n\n".join(parts) + "\n\n" + chains_text()


def available_sections() -> list[str]:
    return sorted(p.stem for p in (OUT / "sections").glob("*.txt"))
