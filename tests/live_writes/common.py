"""Helpers shared by the live write tests: prepare a change, send it, make a draft to work on."""

import re

from dolibarr_mcp.handlers.writes import commit, prepare
from dolibarr_mcp.registry.registry import load_registry
from dolibarr_mcp.undo.handler import UndoHandler
from dolibarr_mcp.undo.ledger import Ledger

# own-user id for an agenda owner: internal lookup (dolibarr_mcp/resolver/users.py keeps only the id), never a tool endpoint
INTERNAL = {("GET", "/users/info")}


def _declared(tool, calls):
    t = load_registry().get(tool).code
    pats = [(e.method, re.compile("^" + re.sub(r"\{\w+\}", "[^/]+", e.path) + "$")) for e in [t.dolibarr_endpoint, *t.supporting_endpoints]]
    return sorted({f"{m} {p}" for m, p in calls if (m, p) not in INTERNAL and not any(m == pm and rx.match(p) for pm, rx in pats)})


def create(c, tool, args):
    calls, get, request = [], c.get, c.request
    c.get = lambda path, **kw: (calls.append(("GET", path)), get(path, **kw))[1]
    c.request = lambda method, path, json=None: (calls.append((method, path)), request(method, path, json))[1]
    try:
        p = prepare(c, tool, args)
        print("\nPREVIEW:", p.preview)
        out = str(commit(c, p))
    finally:
        c.get, c.request = get, request
    assert not _declared(tool, calls), f"{tool} called undeclared endpoints: {_declared(tool, calls)}"
    return p, out


def undo(c, record_type, record_id, tool):
    ledger = Ledger()
    UndoHandler(ledger, lambda u: c).undo("admin", ledger.add(record_type, record_id, "admin", tool, f"{tool}-{record_id}"))


def extras(rec, sent):
    """Fields Dolibarr filled that we did not send (non-empty), for the side-effect report."""
    skip = {"id", "ref", "entity", "tms", "lines", "linkedObjectsIds", "array_options", "module", "element", "table_element"}
    return {
        k: v
        for k, v in rec.items()
        if k not in sent
        and k not in skip
        and isinstance(v, (str, int, float))
        and str(v) not in ("", "0", "0.00000000")
        and any(w in k for w in ("cond", "mode_", "status", "statut", "warehouse", "note", "model", "currency", "percent", "fk_", "priv", "date_"))
    }


def draft_order(c, data, qty=2):
    return create(c, "create_draft_order", {"customer_name": data["customer"], "lines": [{"product": data["product"], "quantity": qty}], "delivery_date": "2027-03-01"})


def delete_order(c, oid):
    if int(c.get(f"/orders/{oid}")["statut"]) != 0:
        c.request("POST", f"/orders/{oid}/settodraft", {"idwarehouse": 0})
    c.request("DELETE", f"/orders/{oid}")
