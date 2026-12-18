"""Read-only calls against the live Dolibarr API. Prints status and response shape; writes docs/endpoint_evidence.json.
Run: python scripts/verify_endpoints.py   (needs DOLAPIKEY in env, or reads D:/ERP/secrets/dolibarr-admin.txt)"""
import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

BASE = os.environ.get("DOLIBARR_BASE_URL", "http://localhost/api/index.php")
KEY = os.environ.get("DOLAPIKEY") or re.search(r"api_key\s*=\s*(\S+)", Path("D:/ERP/secrets/dolibarr-admin.txt").read_text()).group(1)


def call(path, **params):
    url = f"{BASE}{path}" + ("?" + urllib.parse.urlencode(params) if params else "")
    req = urllib.request.Request(url, headers={"DOLAPIKEY": KEY, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read().decode("utf-8") or "{}")


def shape(b):
    if isinstance(b, list):
        return f"list[{len(b)}] keys={sorted(b[0])[:10] if b else []}"
    return f"keys={sorted(b)[:10]}" if isinstance(b, dict) else str(b)[:80]


CASES = [
    ("find_customer: match", "/thirdparties", dict(mode=1, limit=3, sqlfilters="(t.nom:like:'%Pune%')")),
    ("find_customer: no match (empty result)", "/thirdparties", dict(mode=1, limit=3, sqlfilters="(t.nom:like:'%zzzz%')")),
    ("get_customer_summary: one thirdparty", "/thirdparties/5", {}),
    ("get_customer_summary: outstanding invoices", "/thirdparties/5/outstandinginvoices", {}),
    ("get_product_info: by ref", "/products/ref/MIS-FAS-001", {}),
    ("get_product_info: search", "/products", dict(limit=3, sqlfilters="(t.label:like:'%bolt%')")),
    ("check_stock: per warehouse", "/products/1/stock", {}),
    ("list_open_orders: status filter", "/orders", dict(limit=3, sqlfilters="(t.fk_statut:in:1,2)")),
    ("list_open_orders: by customer", "/orders", dict(limit=3, thirdparty_ids="5")),
    ("get_order: one order", "/orders/1", {}),
    ("list_unpaid_invoices", "/invoices", dict(status="unpaid", limit=3)),
    ("todays_agenda", "/agendaevents", dict(limit=3, sqlfilters="(t.datep:>=:'2026-06-01 00:00:00') and (t.datep:<=:'2026-06-30 23:59:59')")),
]

if __name__ == "__main__":
    out = []
    for name, path, params in CASES:
        status, body = call(path, **params)
        out.append({"case": name, "method": "GET", "path": path, "params": params, "status": status, "shape": shape(body)})
        print(f"{status}  {name:46s} {shape(body)[:90]}")
    Path(__file__).resolve().parent.parent.joinpath("docs", "endpoint_evidence.json").write_text(json.dumps(out, indent=1))
