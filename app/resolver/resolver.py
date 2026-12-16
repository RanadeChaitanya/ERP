"""Turns a spoken name into ONE Dolibarr record, or a question. Never guesses.

ok        exactly one record: an exact name match, or the only record that contains every word said
ambiguous several records could be meant, or only a fuzzy (misspelling) match exists: ask, with a distinguishing detail
none      nothing close
"""
from __future__ import annotations

import difflib
import re
from dataclasses import dataclass, field

from ..dolibarr.client import DolibarrClient
from ..registry.resolver_spec import SPECS, THIRDPARTY_MODE, ResolverSpec

SUFFIXES = {"pvt", "ltd", "private", "limited", "co", "company", "inc", "llp", "the"}
LEAD_WORDS = {"item", "product", "sku", "part", "number", "no", "code"}
REF_RE = re.compile(r"^[A-Za-z]{2,}-[A-Za-z]{2,}-\d+$")
FUZZY_MIN = 0.72


@dataclass
class Resolution:
    status: str                      # ok | ambiguous | none
    record: dict | None = None       # the chosen record (ok only); internal use, includes id
    candidates: list[dict] = field(default_factory=list)  # ambiguous: short list with distinguishing details
    question: str = ""               # text to ask the user (ambiguous / none)


def norm(s: str) -> list[str]:
    s = re.sub(r"[^a-z0-9 ]", " ", (s or "").lower().replace("&", " and "))
    return [w for w in s.split() if w and w not in SUFFIXES]


def _like(col: str, term: str) -> str:
    return f"({col}:like:'%{term.replace(chr(39), '')}%')"


def _search(client: DolibarrClient, spec: ResolverSpec, tokens: list[str], extra: dict) -> list[dict]:
    seen: dict = {}
    terms = set(tokens) | {t[:4] for t in tokens if len(t) > 5}   # prefixes catch small misspellings
    for term in sorted(terms):
        flt = "(" + " or ".join(_like(c, term) for c in spec.filter_columns) + ")"
        rows = client.get(spec.endpoint.path, sqlfilters=flt, limit=50, properties=spec.fields_requested, **extra) or []
        for r in rows:
            seen[r[spec.id_field]] = r
    return list(seen.values())


def _score(query: list[str], name: str) -> tuple[str, float]:
    n = norm(name)
    if query == n:
        return "exact", 1.0
    if query and all(q in n for q in query):
        return "contains", 0.9
    ratio = difflib.SequenceMatcher(None, " ".join(query), " ".join(n)).ratio()
    tok = sum(max((difflib.SequenceMatcher(None, q, w).ratio() for w in n), default=0) for q in query) / max(1, len(query))
    return "fuzzy", min(0.85, max(ratio, tok))


def _detail(spec: ResolverSpec, r: dict) -> str:
    parts = [str(r.get(f)).strip() for f in spec.detail_fields if r.get(f)]
    return ", ".join(parts)


def _card(spec: ResolverSpec, r: dict) -> dict:
    return {"name": r.get(spec.name_field), "detail": _detail(spec, r), "id": r[spec.id_field]}


def _ask(spec: ResolverSpec, cands: list[dict], lead: str) -> str:
    names = [f"{c['name']} ({c['detail']})" if c["detail"] else c["name"] for c in cands]
    return f"{lead} " + (", ".join(names[:-1]) + " or " + names[-1] if len(names) > 1 else names[0]) + "?"


def resolve(client: DolibarrClient, kind: str, text: str, *, role: str = "customer") -> Resolution:
    spec = SPECS[kind]
    words = norm(text)
    if kind == "product":
        words = [w for w in words if w not in LEAD_WORDS] or words
        raw = text.strip()
        if REF_RE.match(raw):                       # a full reference is exact
            hit = client.get("/products/ref/" + raw.upper(), includestockdata=0)
            if hit:
                return Resolution("ok", {"id": hit["id"], "ref": hit["ref"], "label": hit["label"]})
    if not words:
        return Resolution("none", question="Which one do you mean?")
    extra = {"mode": THIRDPARTY_MODE[role]} if kind == "thirdparty" else {}
    if kind == "product" and all(w.isdigit() for w in words):   # "item 42": match the numeric tail of a reference
        num = int(words[0])
        rows = [r for r in _search(client, spec, [f"{num:03d}", str(num)], extra) if re.search(rf"-0*{num}$", r.get("ref", ""))]
        return _decide(spec, [(("exact", 1.0), r) for r in rows], text, numeric=True)
    rows = _search(client, spec, words, extra)
    scored = [(_score(words, r.get(spec.name_field, "")), r) for r in rows]
    if kind == "product":  # a product can also be found by its reference text
        scored = [((("exact", 1.0) if norm(r.get("ref", "")) == words else s), r) for s, r in scored]
    return _decide(spec, scored, text)


def _decide(spec: ResolverSpec, scored: list, text: str, numeric: bool = False) -> Resolution:
    exact = [r for (k, _), r in scored if k == "exact"]
    contains = [r for (k, _), r in scored if k == "contains"]
    if len(exact) == 1:
        return Resolution("ok", _full(exact[0]))
    pool = exact or contains
    if len(contains) == 1 and not exact:
        return Resolution("ok", _full(contains[0]))
    if len(pool) > 1:
        cands = [_card(spec, r) for r in sorted(pool, key=lambda r: r.get(spec.name_field, ""))][:5]
        return Resolution("ambiguous", candidates=cands, question=_ask(spec, cands, f"I found more than one match for {text!r}. Which do you mean:"))
    fuzzy = sorted(((s, r) for (k, s), r in scored if k == "fuzzy" and s >= FUZZY_MIN), key=lambda x: -x[0])[:3]
    if fuzzy:  # a misspelling is never accepted on its own: ask
        cands = [_card(spec, r) for _, r in fuzzy]
        return Resolution("ambiguous", candidates=cands, question=_ask(spec, cands, f"I could not find {text!r} exactly. Did you mean"))
    return Resolution("none", question=f"I could not find anything called {text!r}. Can you say the name again?")


def _full(r: dict) -> dict:
    return {k: v for k, v in r.items() if k in ("id", "name", "label", "ref", "town", "zip", "client", "fournisseur", "status", "price")}
