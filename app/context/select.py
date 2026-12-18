"""Which context chunks a request needs.

Laya (a small local decision model) answers one yes/no question per chunk, so a request with several steps can switch on several
chunks at once. Code then adds the linked chunks, and sends everything when nothing is sure: a missing chunk costs a wrong plan,
an extra one costs a few hundred tokens. The keyword picker stays as the baseline and as the fallback when Laya is down.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import dataclass, field
from pathlib import Path

import httpx

DIR = Path(__file__).parent / "chunks"
INDEX: dict[str, dict] = json.loads((DIR / "index.json").read_text(encoding="utf-8"))
ORDER = list(INDEX)  # chunks always appear in this order, so the start of the prompt repeats and the model's cache keeps working
log = logging.getLogger("context")


@dataclass(frozen=True)
class Selection:
    ids: list[str]
    scores: dict[str, float] = field(default_factory=dict)
    backend: str = "keyword"
    note: str = ""  # why everything was sent, or why the keyword picker was used

    @property
    def sections(self) -> list[str]:
        """The capability-index areas these chunks cover: they decide which tools are sent."""
        return list(dict.fromkeys(s for i in self.ids for s in INDEX[i]["sections"]))


def text(chunk_id: str) -> str:
    return (DIR / f"{chunk_id}.md").read_text(encoding="utf-8")


def with_links(ids: set[str]) -> list[str]:
    """The picked chunks plus what they link to, in the fixed order."""
    out = set(ids)
    for i in ids:
        out.update(INDEX[i]["links"])
    return [i for i in ORDER if i in out]


# Chunks with no area of their own are switched on by words (the area picker cannot see them).
WORDS = {
    "corrections_undo": r"\b(undo|delete|remove|cancel|reopen|re-open|back to draft|merge|duplicate|wrong|mistake)\b",
    "reports": r"\b(summar\w+|report|top \w+|most|ranking|rank|how many|how much|total|average|explain|what does|how does|what is a)\b",
    "navigation": r"\b(open|show me|take me|go to|where (do|can|is)|navigate|screen|page|menu)\b",
    "purchasing_screen_only": r"\b(supplier|purchase|vendor|ship|shipping|shipment|deliver\w*|credit note|receive goods|pay our)\b",
    "documents_pdf": r"\b(pdf|print|email|e-mail|mail|send (the|that|it)|document)\b",
    "bank_cash": r"\b(bank|cash|petty|transfer|account)\b",
}


def by_keywords(request: str, history: list[str] | None = None) -> Selection:
    from ..registry.picker import pick

    picked = pick(request, history)
    ids = {c for c, v in INDEX.items() if v["sections"] and v["sections"][0] in picked.sections}
    low = request.lower()
    ids |= {c for c, rx in WORDS.items() if re.search(rx, low)}
    if picked.low_confidence or not ids:
        return Selection(list(ORDER), backend="keyword", note="unsure: every chunk")
    return Selection(with_links(ids), backend="keyword")


def by_laya(request: str, url: str, threshold: float, timeout: float = 5.0, max_chunks: int = 7) -> Selection:
    body = {"model": "english", "state": request,
            "questions": {i: {"type": "noul", "instructions": v["question"]} for i, v in INDEX.items()}}
    answers = httpx.post(url.rstrip("/") + "/v1/systemone", json=body, timeout=timeout).raise_for_status().json()["answers"]
    scores = {i: float(answers[i]["noul"]) for i in INDEX if i in answers}
    ids = {i for i, p in scores.items() if p >= threshold}
    if not ids:
        return Selection(list(ORDER), scores, "laya", "nothing was sure: every chunk")
    chosen = with_links(ids)
    if len(chosen) > max_chunks:  # keep the surest ones, then the links of those
        top = sorted(ids, key=lambda i: -scores[i])[:max_chunks]
        chosen = with_links(set(top))[:max_chunks + 2]
    return Selection(chosen, scores, "laya")


_TINY: dict = {}


def by_tiny(request: str, threshold: float) -> Selection:
    """The small trained classifier: static embeddings + one logistic regression per chunk (about 4 ms on CPU). Train it with scripts/train_chunk_classifier.py."""
    import numpy as np

    if not _TINY:
        from model2vec import StaticModel

        w = np.load(DIR.parent / "model" / "chunks.npz")
        _TINY.update(m=StaticModel.from_pretrained("minishlab/potion-base-8M"), W=w["W"], B=w["B"], ids=list(w["ids"]))
    p = 1 / (1 + np.exp(-(_TINY["m"].encode([request])[0] @ _TINY["W"].T + _TINY["B"])))
    scores = dict(zip(_TINY["ids"], map(float, p)))
    ids = {i for i, v in scores.items() if v >= threshold}
    return Selection(with_links(ids), scores, "tiny") if ids else Selection(list(ORDER), scores, "tiny", "nothing was sure: every chunk")


def select(request: str, history: list[str] | None, backend: str, url: str, threshold: float) -> Selection:
    if backend == "tiny":
        try:
            return by_tiny(request, 0.15)
        except (OSError, KeyError, ImportError) as e:
            log.warning("tiny classifier unavailable, using keywords: %s", type(e).__name__)
    if backend == "laya":
        try:
            return by_laya(request, url, threshold)
        except (httpx.HTTPError, KeyError, ValueError) as e:
            log.warning("laya unavailable, using keywords: %s", type(e).__name__)
            sel = by_keywords(request, history)
            return Selection(sel.ids, sel.scores, "keyword", "laya was unavailable")
    return by_keywords(request, history)
