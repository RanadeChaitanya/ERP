"""The words a person says yes to. Built by our code from resolved records; the model never writes or edits them.

The handler's prepare() renders the sentence (names with town, references, quantities, amounts); this adds the warnings.
Free text the person dictated (a title, a note) appears in it, so they can check it.
"""

from __future__ import annotations

from ..handlers.writes import Prepared


def screen(p: Prepared, extra: list[str], strong: bool) -> str:
    how = "Type the code and press Confirm." if strong else "Press Confirm to go ahead, or Cancel to drop it."
    return "\n".join([p.preview, *[f"Warning: {w}" for w in [*p.warnings, *extra]], how])


def spoken(p: Prepared, extra: list[str], strong: bool) -> str:
    short = p.preview.split("\n")[0]
    warned = " There is a warning on screen." if p.warnings or extra else ""
    return f"{short}{warned} " + ("Please confirm on screen with the code." if strong else "Press Confirm on screen, or say no.")
