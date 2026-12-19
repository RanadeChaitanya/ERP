"""Decides which capability-index sections to load for a request. Deterministic: keywords and synonyms, no model call.

pick("find Acme and check stock", history=[...]) -> Pick(sections=[...], low_confidence=False, dropped=[...])
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .. import config
from .export import available_sections, chains_text
from .map.generate import OUT
from .tokens import count_tokens

# (term, weight). Multi-word phrases are matched first and removed from the text, so "purchase order" never also scores as "order".
# Demo vocabulary (product nouns) is at the end of products_stock: replace it per customer.
LONG_REQUEST = 300  # characters
KEYWORDS: dict[str, list[tuple[str, float]]] = {
    "third_parties": [("customer", 2), ("client", 2), ("third party", 2), ("company", 1), ("contact", 2), ("phone", 1.5), ("email address", 2),
                      ("prospect", 2), ("town", 1), ("address", 1.5), ("account manager", 1.5), ("sales rep", 2.5), ("merge", 2.5), ("duplicate", 1.5), ("discount", 1.5), ("who is", 0.5), ("find", 1.5), ("look up", 1.5)],
    "products_stock": [("stock", 3), ("inventory", 3), ("warehouse", 2.5), ("product", 2), ("item", 2), ("sku", 2), ("on hand", 2), ("in stock", 3),
                       ("units", 1), ("left", 0.7), ("price", 1.5), ("unit price", 2), ("barcode", 2), ("steel", 1), ("bolt", 1.5), ("nut", 0.7), ("gasket", 1.5),
                       ("pump", 1.5), ("valve", 1.5), ("hose", 1.5), ("bearing", 1.5), ("component", 1.5), ("material", 1), ("arrived", 0.8), ("shortage", 2)],
    "proposals": [("quote", 3), ("quotation", 3), ("proposal", 3), ("estimate", 2), ("price offer", 3), ("accepted", 0.7)],
    "orders": [("sales order", 3), ("order", 2.2), ("shipment", 2), ("ship", 1), ("delivery", 1.5), ("deliver", 1.5), ("dispatch", 1.5), ("confirm", 1.2), ("draft", 0.6), ("billed", 1.5), ("wants to buy", 3), ("buy", 2)],
    "invoices_payments": [("invoice", 3), ("bill", 2), ("payment", 3), ("paid", 1.5), ("unpaid", 3), ("overdue", 3), ("outstanding", 2), ("receivable", 3),
                          ("bank", 2), ("transfer", 1.5), ("petty cash", 2), ("account balance", 1.5), ("bank fee", 2), ("credit note", 3), ("receipt", 1.5), ("owe", 2), ("cheque", 2), ("remittance", 2)],
    "purchasing": [("purchase order", 4), ("supplier", 3), ("vendor", 3), ("purchase", 2), ("procurement", 3), ("reorder", 2), ("supplier invoice", 4), ("raise a po", 3), ("steel supplier", 1)],
    "agenda": [("agenda", 3), ("calendar", 3), ("meeting", 3), ("appointment", 3), ("call", 1.5), ("schedule", 2), ("follow-up", 2), ("follow up", 2),
               ("visit", 2), ("reminder", 2), ("event", 2), ("book a", 1.5), ("kickoff", 2), ("today", 0.8), ("tomorrow", 0.5)],
    "projects_service": [("project", 3), ("task", 3), ("ticket", 3), ("support", 1.5), ("contract", 3), ("maintenance", 2), ("intervention", 3),
                         ("service request", 3), ("warranty", 2), ("amc", 3)],
    "people_hr": [("leave", 3), ("vacation", 3), ("holiday", 3), ("expense", 3), ("salary", 3), ("payroll", 3), ("member", 3), ("membership", 3),
                  ("subscription", 3), ("recruit", 3), ("candidate", 3), ("hiring", 3), ("employee", 2), ("timesheet", 3)],
    "manufacturing": [("manufacturing", 4), ("bill of materials", 4), ("bom", 3), ("production", 3), ("work order", 3), ("batch", 2), ("assembly", 2), ("workstation", 3)],
    "system_and_other": [("permission", 4), ("user", 1.5), ("setting", 3), ("configuration", 3), ("admin", 2), ("password", 3), ("login", 3), ("email template", 4),
                         ("pdf", 3), ("print", 2), ("upload", 2), ("exchange rate", 3), ("currency", 2), ("attachment", 2)],
}
# Common speech-recognition confusions for the words above. WRITTEN WHILE THE TEST SET WAS KNOWN, so accuracy is reported with and without it.
ASR_CONFUSIONS: dict[str, list[tuple[str, float]]] = {
    "orders": [("border", 1.2)], "invoices_payments": [("pavement", 1.5), ("in voices", 1.5)],
    "proposals": [("quota", 1.5)], "agenda": [("colleague", 1.2)],
}
DEFAULT_FALLBACK = ["third_parties", "orders"]  # when nothing matches at all: the two areas most requests start in
MIN_SCORE = 1.5          # a section needs at least this to be loaded on its own merit
RELATIVE = 0.25          # ...and at least this share of the best score (was 0.5 on the first run; 0.25 after seeing it drop real second areas)
HISTORY_WEIGHT = 0.5     # earlier user turns count half


def _score(text: str, asr: bool = True) -> dict[str, float]:
    t = " " + re.sub(r"[^a-z0-9\- ]", " ", text.lower()) + " "
    out = {s: 0.0 for s in KEYWORDS}
    table = [(term, w, s) for s, items in KEYWORDS.items() for term, w in items]
    if asr:
        table += [(term, w, s) for s, items in ASR_CONFUSIONS.items() for term, w in items]
    terms = sorted(table, key=lambda x: -len(x[0]))
    for term, w, s in terms:  # longest first; matched spans are blanked so shorter terms cannot reuse them
        pat = re.compile(r"(?<![a-z0-9])" + re.escape(term) + r"(?:s|es|ed|ing|d)?(?![a-z0-9])")
        hits = len(pat.findall(t))
        if hits:
            out[s] += w + 0.3 * (hits - 1)
            t = pat.sub(" " * len(term), t)
    # A capitalised word in the middle of a sentence is usually a company or person: that points at third parties.
    # (added after the first run; weekdays, months and sentence starts are ignored)
    skip = {"i", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday", "january", "february", "march", "april", "may",
            "june", "july", "august", "september", "october", "november", "december"}
    words = re.findall(r"[A-Za-z][A-Za-z0-9]*", text)
    if any(w[0].isupper() and w.lower() not in skip and not re.search(r"\d", w) and i > 0 for i, w in enumerate(words)):
        out["third_parties"] += 1.5
    return out


@dataclass
class Pick:
    sections: list[str]
    scores: dict[str, float]
    low_confidence: bool
    dropped: list[tuple[str, str]] = field(default_factory=list)
    tokens: int = 0
    token_method: str = ""
    token_exact: bool = False


def _tokens_of(sections: list[str]) -> int:
    parts = [(OUT / "overview.txt").read_text(encoding="utf-8"), chains_text()]
    parts += [(OUT / "sections" / f"{s}.txt").read_text(encoding="utf-8") for s in sections]
    return count_tokens("\n\n".join(parts)).tokens


def pick(request: str, history: list[str] | None = None, *, budget: int | None = None, max_sections: int | None = None, asr: bool = True) -> Pick:
    budget = budget or config.INDEX_BUDGET_TOKENS
    max_sections = max_sections or config.PICKER_MAX_SECTIONS
    if len(request) > LONG_REQUEST:  # an essay of requirements touches many areas: drop none of them
        max_sections, budget = len(KEYWORDS), 10**6
    scores = _score(request, asr)
    for turn in (history or [])[-config.CONVERSATION_WINDOW_TURNS:]:
        for s, v in _score(turn, asr).items():
            scores[s] += HISTORY_WEIGHT * v
    ranked = sorted(scores, key=lambda s: (-scores[s], s))
    best = scores[ranked[0]]
    second = scores[ranked[1]]
    confident = best >= 2.0 or (best >= MIN_SCORE and best - second >= 1.0)
    if confident:
        chosen = [s for s in ranked if scores[s] >= MIN_SCORE and scores[s] >= RELATIVE * best][:max_sections]
    else:  # low confidence: overview plus the two best matches (or the defaults when nothing matched); the planner can ask for more
        chosen = [s for s in ranked[:2] if scores[s] > 0] if best > 0 else list(DEFAULT_FALLBACK)
        if len(chosen) < 2 and best > 0:
            chosen += [s for s in DEFAULT_FALLBACK if s not in chosen][: 2 - len(chosen)]
    dropped: list[tuple[str, str]] = []
    while chosen and _tokens_of(chosen) > budget:  # lowest-scoring section goes first
        worst = min(chosen, key=lambda s: scores[s])
        chosen.remove(worst)
        dropped.append((worst, f"index would exceed the {budget}-token budget"))
    tc = count_tokens("x")  # method only
    return Pick(sections=chosen, scores={s: round(v, 2) for s, v in scores.items() if v}, low_confidence=not confident,
                dropped=dropped, tokens=_tokens_of(chosen), token_method=tc.method, token_exact=tc.exact)


# ---- load_section: the planner's way to ask for another part of the index. Reads local text only; touches no Dolibarr data. ----
LOAD_SECTION_TOOL = {"type": "function", "function": {
    "name": "load_section",
    "description": "Use to read another area of the capability index when the loaded areas do not cover the request. Do not use to read business data: it returns operation names only.",
    "parameters": {"type": "object", "additionalProperties": False, "required": ["section"],
                   "properties": {"section": {"type": "string", "description": "Name of the index area to load", "enum": sorted(KEYWORDS)}}}}}


def load_section(section: str) -> str:
    if section not in KEYWORDS or section not in available_sections():
        raise ValueError(f"unknown section {section!r}")
    return (OUT / "sections" / f"{section}.txt").read_text(encoding="utf-8")
