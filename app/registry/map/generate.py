"""Generate the capability index from the LIVE Dolibarr API specification.

    python -m app.registry.map.generate            # fetch the spec from the running instance, then generate
    python -m app.registry.map.generate --cached   # reuse map/swagger.json

Nothing in the index is typed by hand except NEXT (known follow-on steps) and AREAS (which resource belongs to which section).
"""
from __future__ import annotations

import json
import os
import re
import sys
import urllib.request
from collections import Counter, OrderedDict
from pathlib import Path

from ..models import MapEntry
from ..registry import load_registry
from ..tokens import count_tokens
from .classify import blocked_reason, resource_of

HERE = Path(__file__).parent
OUT = HERE / "generated"
SPEC = HERE / "swagger.json"
BASE = os.environ.get("DOLIBARR_BASE_URL", "http://localhost/api/index.php")

# Resource -> section. Sections keep each prompt slice small. Unlisted resources fall into "other".
AREAS = OrderedDict([
    ("third_parties", ["thirdparties", "contacts"]),
    ("products_stock", ["products", "stockmovements", "warehouses", "productlots", "categories"]),
    ("proposals", ["proposals", "supplierproposals"]),
    ("orders", ["orders", "shipments", "receptions"]),
    ("invoices_payments", ["invoices", "paiements", "bankaccounts", "salaries"]),
    ("purchasing", ["supplierorders", "supplierinvoices"]),
    ("agenda", ["agendaevents"]),
    ("projects_service", ["projects", "tasks", "tickets", "interventions", "contracts"]),
    ("people_hr", ["holidays", "expensereports", "members", "memberstypes", "subscriptions", "recruitments", "donations"]),
    ("manufacturing", ["boms", "mos", "workstations", "knowledgemanagement"]),
    ("system_and_other", ["users", "setup", "login", "status", "documents", "emailtemplates", "objectlinks", "multicurrencies", "accountancy"]),
])
AREA_OF = {r: a for a, rs in AREAS.items() for r in rs}

# Follow-on steps people usually take. Spec keys ("METHOD path"); entries that do not exist in the spec are dropped.
NEXT = {
    "GET /thirdparties": ["GET /thirdparties/{id}", "GET /orders", "GET /invoices", "POST /orders", "POST /proposals"],
    "GET /products": ["GET /products/{id}/stock", "GET /products/ref/{ref}"],
    "GET /products/ref/{ref}": ["GET /products/{id}/stock", "POST /orders", "POST /proposals"],
    "GET /products/{id}/stock": ["POST /orders", "POST /proposals"],
    "POST /proposals": ["POST /proposals/{id}/validate", "POST /proposals/{id}/line"],
    "POST /proposals/{id}/validate": ["POST /proposals/{id}/close", "POST /orders/createfromproposal/{proposalid}"],
    "POST /orders": ["POST /orders/{id}/validate", "POST /orders/{id}/lines"],
    "POST /orders/{id}/validate": ["POST /invoices/createfromorder/{orderid}", "POST /orders/{id}/shipment"],
    "POST /invoices/createfromorder/{orderid}": ["POST /invoices/{id}/validate"],
    "POST /invoices": ["POST /invoices/{id}/validate"],
    "POST /invoices/{id}/validate": ["POST /invoices/{id}/payments"],
    "GET /invoices": ["GET /invoices/{id}", "POST /invoices/{id}/payments", "POST /agendaevents"],
    "GET /orders": ["GET /orders/{id}", "POST /orders/{id}/validate"],
    "GET /agendaevents": ["GET /agendaevents/{id}"],
}


def fetch_spec() -> None:
    key = os.environ.get("DOLAPIKEY") or re.search(
        r"api_key\s*=\s*(\S+)", Path("D:/ERP/secrets/dolibarr-admin.txt").read_text()).group(1)
    req = urllib.request.Request(f"{BASE}/explorer/swagger.json", headers={"DOLAPIKEY": key})
    with urllib.request.urlopen(req, timeout=300) as r:  # slow: Dolibarr scans every module on this call
        SPEC.write_bytes(r.read())


def clean(text: str) -> str:
    text = re.sub(r"[^\x20-\x7e]", "", text or "")  # the spec carries emoji and other non-ascii marks
    return re.sub(r"\s+", " ", text).strip()


def singular(res: str) -> str:
    return {"thirdparties": "third party", "proposals": "quote", "supplierproposals": "supplier quote", "bankaccounts": "bank account",
            "invoices": "invoice", "orders": "order", "products": "product", "agendaevents": "agenda event"}.get(res, res.rstrip("s"))


PREFIX = {"GET": "get", "POST": "add", "PUT": "update", "DELETE": "delete"}


def op_action(method: str, segs: list[str], prefixed: bool = False) -> str:
    words = [re.sub(r"\W+", "_", x) for x in segs[1:] if not x.startswith("{")]
    params = [x.strip("{}") for x in segs[1:] if x.startswith("{")]
    tail = "_".join(words)
    if not tail:
        return {"GET": "get" if params else "list", "POST": "create", "PUT": "update", "DELETE": "delete"}[method]
    if tail in ("ref", "ref_ext", "ref_int", "email", "barcode", "name"):
        return f"get_by_{tail}"
    name = tail if (method in ("GET", "POST") and not prefixed) else f"{PREFIX[method]}_{tail}"
    if len(params) > 1:
        name += f"_by_{params[-1]}"
    return name


def returns_of(method: str, segs: list[str], res: str) -> str:
    has_id = any(x.startswith("{") for x in segs[1:])
    tail = " ".join(x for x in segs[1:] if not x.startswith("{")).replace("_", " ")
    if method == "GET":
        if not tail:
            return f"one {singular(res)}" if has_id else f"list of {res}"
        return f"{tail} of one {singular(res)}" if has_id else f"{tail} of {res}"
    if method == "POST":
        return f"new {singular(res)} id" if len(segs) == 1 else f"updated {singular(res)}"
    if method == "PUT":
        return f"updated {singular(res)}"
    return "confirmation"


def build_entries(spec: dict) -> list[MapEntry]:
    reg = load_registry()
    cover: dict[str, tuple[str, str]] = {}  # "METHOD path" -> (status, tool)
    rank: dict[str, tuple[int, int]] = {}  # primary endpoint of a tool beats a supporting read; callable beats planned
    for t in reg.list():
        for i, e in enumerate([t.code.dolibarr_endpoint, *t.code.supporting_endpoints]):
            st = "callable" if (t.code.enabled and t.code.status == "callable") else "planned"
            r = (int(i == 0), int(st == "callable"))
            if e.key not in rank or r > rank[e.key]:
                rank[e.key], cover[e.key] = r, (st, t.name)

    raw = []
    for path, item in spec["paths"].items():
        for method, o in item.items():
            if method not in ("get", "post", "put", "delete"):
                continue
            segs = path.strip("/").split("/")
            raw.append([f"{segs[0]}.{op_action(method.upper(), segs)}", method.upper(), path, o, segs[0], segs])
    dupes = Counter(r[0] for r in raw)
    for r in raw:  # same short name on two operations: say the verb in the name
        if dupes[r[0]] > 1:
            r[0] = f"{r[4]}.{op_action(r[1], r[5], prefixed=True)}"
    raw = [tuple(r) for r in raw]

    seen: Counter = Counter()
    names: dict[str, str] = {}
    entries: list[MapEntry] = []
    for name, method, path, o, res, segs in raw:
        seen[name] += 1
        uniq = name if seen[name] == 1 else f"{name}_{method.lower()}{seen[name]}"
        names[f"{method} {path}"] = uniq

    for name, method, path, o, res, segs in raw:
        key = f"{method} {path}"
        reason = blocked_reason(method, path)
        status, tool = ("blocked", None) if reason else cover.get(key, ("planned", None))
        needs = []
        for p in o.get("parameters", []):
            n_ = p["name"]
            if p["in"] == "body":
                needs.append("details to save")
            elif p.get("required"):
                needs.append(f"{singular(res)} record" if n_ == "id" else n_)
        before = []
        if any(x.startswith("{") for x in segs[1:]) and f"GET /{res}" in names and key != f"GET /{res}":
            before.append(names[f"GET /{res}"])
        after = [names[k] for k in NEXT.get(key, []) if k in names]
        for src, dst in NEXT.items():
            if key in dst and src in names and names[src] not in before:
                before.append(names[src])
        entries.append(MapEntry(
            op=names[key], area=AREA_OF.get(res, "other"), method=method, path=path,
            summary=clean(o.get("summary", ""))[:90], needs=needs or ["nothing"], returns=returns_of(method, segs, res),
            before=before[:3], after=after[:3], status=status, tool=tool, reason=reason))
    return entries


def line(e: MapEntry) -> str:
    tag = e.status + (f":{e.tool}" if e.tool else "")
    bits = [e.op, tag, "needs " + ", ".join(e.needs), "returns " + e.returns]
    if e.tool:  # before/after hints only for operations a tool can actually perform: planning needs them there, and it keeps sections small
        if e.before:
            bits.append("first " + ", ".join(e.before))
        if e.after:
            bits.append("then " + ", ".join(e.after))
    return " | ".join(bits)


OVERVIEW_RULES = """\
CAPABILITY INDEX (Dolibarr 24.0.4). One line per backend operation: name | status | needs | returns | first (what is usually done before it) | then (what usually follows).
Status: callable = you can call it through the tool of that name. planned = no tool yet, say it is not available yet. blocked = never available by voice.
Blocked covers every delete, bulk change, user and permission, configuration and accounting-closure operation: explain that it cannot be done by voice and point the user to the normal Dolibarr screen.
Use the index to plan multi-step requests. Only call tools from the tool list. A write always needs its own confirmation."""


def render(entries: list[MapEntry]) -> dict[str, str]:
    by_area: dict[str, list[MapEntry]] = {}
    for e in entries:
        by_area.setdefault(e.area, []).append(e)
    sections: dict[str, str] = {}
    for area, es in by_area.items():
        live = [e for e in es if e.status != "blocked"]
        blocked = [e.op for e in es if e.status == "blocked"]
        text = [f"## {area}"] + [line(e) for e in live if e.tool]
        rest: dict[str, list[str]] = {}
        for e in live:
            if not e.tool:  # nothing can run these yet: names only, full detail stays in capability_index.json
                resource, _, op = e.op.partition(".")
                rest.setdefault(resource, []).append(op)
        if rest:
            text.append("planned, no voice tool yet (point the person to the normal Dolibarr screen):")
            text += [f"  {r}: " + ", ".join(ops) for r, ops in rest.items()]
        if blocked:
            text.append("blocked (never by voice): " + ", ".join(blocked))
        sections[area] = "\n".join(text)
    ov = [OVERVIEW_RULES, "", "Sections (ask for one when the request needs it):"]
    for area, es in by_area.items():
        c = Counter(e.status for e in es)
        callable_tools = sorted({e.tool for e in es if e.status == "callable" and e.tool})
        ov.append(f"- {area}: {len(es)} ops ({c['callable']} callable, {c['planned']} planned, {c['blocked']} blocked)" + (f"; tools: {', '.join(callable_tools)}" if callable_tools else ""))
    return {"overview": "\n".join(ov), **sections}


def approx_tokens(text: str) -> int:
    """Real tokenizer when reachable (see tokens.py), otherwise an estimate; the method is recorded in sizes.json."""
    return count_tokens(text).tokens


def main(argv: list[str]) -> None:
    if "--cached" not in argv:
        fetch_spec()
    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    entries = build_entries(spec)
    import shutil
    shutil.rmtree(OUT / "sections", ignore_errors=True)  # drop sections from older runs
    OUT.mkdir(exist_ok=True)
    (OUT / "capability_index.json").write_text(json.dumps([e.model_dump() for e in entries], indent=1), encoding="utf-8")
    secs = render(entries)
    (OUT / "sections").mkdir(exist_ok=True)
    for k, v in secs.items():
        (OUT / ("overview.txt" if k == "overview" else f"sections/{k}.txt")).write_text(v, encoding="utf-8")
    full = secs["overview"] + "\n\n" + "\n\n".join(v for k, v in secs.items() if k != "overview")
    (OUT / "index_full.txt").write_text(full, encoding="utf-8")
    cov = Counter(e.status for e in entries)
    by_area = {a: dict(Counter(e.status for e in entries if e.area == a)) for a in sorted({e.area for e in entries})}
    (OUT / "coverage.json").write_text(json.dumps({"operations": len(entries), "by_status": dict(cov), "by_area": by_area,
                                                    "spec_paths": len(spec["paths"])}, indent=1), encoding="utf-8")
    sizes = {"full_index": {"chars": len(full), "tokens_est": approx_tokens(full)},
             "overview": {"chars": len(secs["overview"]), "tokens_est": approx_tokens(secs["overview"])},
             "sections": {k: {"chars": len(v), "tokens_est": approx_tokens(v)} for k, v in secs.items() if k != "overview"},
             "method": count_tokens("x").method, "exact": count_tokens("x").exact,
             "note": "exact=false means every figure is an ESTIMATE (characters / 3.6): no API key for the provider's tokenizer."}
    (OUT / "sizes.json").write_text(json.dumps(sizes, indent=1), encoding="utf-8")
    print(f"{len(entries)} operations: {dict(cov)}")
    print("full index", sizes["full_index"]["tokens_est"], "tokens; overview", sizes["overview"]["tokens_est"], "| method:", sizes["method"], "exact" if sizes["exact"] else "ESTIMATE")


if __name__ == "__main__":
    main(sys.argv[1:])
