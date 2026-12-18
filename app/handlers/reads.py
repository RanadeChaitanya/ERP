"""Executors for the read tools. Every word the person sees about a record is written here, by our code.

Each answer has two renderings: `screen`/`spoken` for the person, and `data`, what the model may see to plan a next step
(no phone numbers, email addresses or other details it does not need).
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime

from ..dolibarr.client import DolibarrClient
from .writes import NeedsAnswer, _by_ref, _money, _one, _status

MAX_ROWS = 100  # shortcut: one page only; paginate when a list can be longer than this
SHOWN = 10
ORDER_STATUS = {-1: "cancelled", 0: "draft", 1: "confirmed", 2: "shipping", 3: "delivered"}
QUOTE_STATUS = {0: "draft", 1: "open", 2: "accepted", 3: "declined", 4: "billed"}
INVOICE_STATUS = {0: "draft", 1: "unpaid", 2: "paid", 3: "abandoned"}
SUPPLIER_STATUS = {0: "draft", 1: "validated", 2: "approved", 3: "ordered", 4: "partly received", 5: "received", 6: "cancelled", 7: "cancelled", 9: "refused"}


@dataclass(frozen=True)
class ReadResult:
    screen: str
    spoken: str
    data: str = ""
    link: str = ""  # a Dolibarr page the panel should open (navigation only)

    def __post_init__(self):
        if not self.data:
            object.__setattr__(self, "data", self.screen)


def _rows(c: DolibarrClient, path: str, **params) -> list[dict]:
    return c.get(path, limit=params.pop("limit", MAX_ROWS), **params) or []


def _day(ts) -> str:
    return date.fromtimestamp(int(ts)).isoformat() if ts else "no date"


def _listing(title: str, lines: list[str], empty: str, spoken_each: int = 3) -> ReadResult:
    if not lines:
        return ReadResult(empty, empty)
    count = f"{len(lines)}{'+' if len(lines) >= MAX_ROWS else ''}"
    more = f"\n... and {len(lines) - SHOWN} more" if len(lines) > SHOWN else ""
    screen = f"{title}: {count}\n" + "\n".join(lines[:SHOWN]) + more
    spoken = f"{title}: {count}. " + ". ".join(lines[:spoken_each]) + ("." if len(lines) <= spoken_each else ". The rest is on screen.")
    return ReadResult(screen, spoken)


def _names(c: DolibarrClient) -> Callable[[object], str]:
    cache: dict[str, str] = {}

    def name(socid) -> str:
        key = str(socid or "")
        if not key or key == "0":
            return "no customer"
        if key not in cache:
            cache[key] = (c.get(f"/thirdparties/{key}") or {}).get("name") or "unknown"
        return cache[key]

    return name


def _for_party(c: DolibarrClient, a: dict, arg: str = "customer_name", role: str = "customer") -> tuple[dict, str]:
    """(query parameters, ' for Name') when the request names a company."""
    if not a.get(arg):
        return {}, ""
    party = _one(c, "thirdparty", a[arg], role)
    return {"thirdparty_ids": party["id"]}, f" for {party['name']}"


def find_customer(c, a):
    if not a.get("customer_name"):
        rows = _rows(c, "/thirdparties", mode=1, sortfield="t.datec", sortorder="DESC", limit=min(int(a.get("limit") or 10), 50))
        lines = [r["name"] + (f", {r['town']}" if r.get("town") else "") for r in rows]
        return _listing(f"Newest {len(rows)} customers", lines, "There are no customers yet.")
    term = a["customer_name"].replace("'", "").strip()
    rows = _rows(c, "/thirdparties", mode=1, sqlfilters=f"((t.nom:like:'%{term}%') or (t.name_alias:like:'%{term}%'))")
    lines = [f"{r['name']}, {r.get('town') or 'no town'}{'' if str(r.get('status')) == '1' else ', closed'}" for r in rows]
    full = [f"{line}{', ' + r['phone'] if r.get('phone') else ''}{', ' + r['email'] if r.get('email') else ''}" for line, r in zip(lines, rows, strict=True)]
    out = _listing("Customers found", full, f"I found no customer matching {term}.")
    return ReadResult(out.screen, _listing("Customers found", lines, out.spoken).spoken, _listing("Customers found", lines, out.screen).screen)


def get_customer_summary(c, a):
    cust = _one(c, "thirdparty", a["customer_name"])
    unpaid = (c.get(f"/thirdparties/{cust['id']}/outstandinginvoices") or {}).get("opened") or 0
    open_orders = len(_rows(c, "/orders", thirdparty_ids=cust["id"], sqlfilters="(t.fk_statut:in:0,1,2)"))
    text = f"{cust['name']}: unpaid invoices {_money(unpaid)}, open orders {open_orders}."
    return ReadResult(text, text)


def get_product_info(c, a):
    p = c.get(f"/products/{_one(c, 'product', a['product'])['id']}")
    text = f"{p['label']} ({p['ref']}): price {_money(p.get('price') or 0)} before tax, tax {float(p.get('tva_tx') or 0):g}%."
    extra = f"\n{p['description'].strip()[:300]}" if (p.get("description") or "").strip() else ""
    return ReadResult(text + extra, text)


def check_stock(c, a):
    product = _one(c, "product", a["product"])
    stock = (c.get(f"/products/{product['id']}/stock") or {}).get("stock_warehouses") or {}
    warehouses = {str(w["id"]): w.get("label") or w.get("ref") for w in _rows(c, "/warehouses")}
    per = {warehouses.get(str(k), f"warehouse {k}"): float(v.get("real") or 0) for k, v in stock.items()} if isinstance(stock, dict) else {}
    wanted = (a.get("warehouse") or "").strip().lower()
    if wanted:
        match = [n for n in warehouses.values() if wanted in n.lower()]
        if len(match) != 1:
            raise NeedsAnswer("Which warehouse do you mean?", list(warehouses.values()))
        per = {match[0]: per.get(match[0], 0)}
    name = product.get("label") or product.get("ref")
    total = sum(per.values())
    detail = ", ".join(f"{n}: {q:g}" for n, q in per.items())
    text = f"{name}: {total:g} units on hand" + (f" ({detail})." if detail else ".")
    return ReadResult(text, f"{name}: {total:g} units on hand.", text)


def list_open_orders(c, a):
    params, who = _for_party(c, a)
    rows = _rows(c, "/orders", sqlfilters="(t.fk_statut:in:0,1,2)", sortfield="t.rowid", sortorder="DESC", **params)
    name = _names(c)
    lines = [f"{o['ref']}, {name(o['socid'])}, {_money(o['total_ttc'])}, {ORDER_STATUS.get(_status(o), '?')}" for o in rows[:SHOWN]]
    lines += [o["ref"] for o in rows[SHOWN:]]
    return _listing(f"Open orders{who}", lines, f"No open orders{who}.")


def get_order(c, a):
    o = _by_ref(c, "/orders", a["order_reference"])
    lines = [f"{float(x['qty']):g} x {x.get('product_label') or x.get('desc') or 'item'}: {_money(x['total_ttc'])}" for x in o.get("lines") or []]
    head = f"{o['ref']} for {_names(c)(o['socid'])}: {ORDER_STATUS.get(_status(o), '?')}, total {_money(o['total_ttc'])}, delivery {_day(o.get('delivery_date'))}."
    return ReadResult("\n".join([head, *lines]), head)


def list_unpaid_invoices(c, a):
    params, who = {}, ""
    if a.get("customer_name"):
        params, who = _for_party(c, a)
    rows = _rows(c, "/invoices", status="unpaid", sortfield="t.date_lim_reglement", **params)
    minimum = a.get("days_overdue_min") or (1 if a.get("overdue_only") else 0)
    today = date.today()

    def overdue(i) -> int:
        due = i.get("date_lim_reglement")
        return (today - date.fromtimestamp(int(due))).days if due else 0

    # type 2 is a credit note: money we owe back, not an invoice the customer owes
    rows = [i for i in rows if str(i.get("type")) != "2" and (not minimum or overdue(i) >= minimum)]
    name = _names(c)
    total = sum(float(i.get("remaintopay") or i["total_ttc"]) for i in rows)
    lines = [f"{i['ref']}, {name(i['socid'])}, {_money(i.get('remaintopay') or i['total_ttc'])}, due {_day(i.get('date_lim_reglement'))}" for i in rows[:SHOWN]]
    lines += [i["ref"] for i in rows[SHOWN:]]
    kind = "Overdue invoices" if minimum else "Unpaid invoices"
    return _listing(f"{kind}{who}, {_money(total)} in total", lines, f"No {kind.lower()}{who}.")


def get_invoice(c, a):
    i = _by_ref(c, "/invoices", a["invoice_reference"])
    state = INVOICE_STATUS.get(_status(i), "?")
    left = f", still to pay {_money(i['remaintopay'])}" if state == "unpaid" and i.get("remaintopay") is not None else ""
    head = f"{i['ref']} for {_names(c)(i['socid'])}: {state}, total {_money(i['total_ttc'])}{left}, due {_day(i.get('date_lim_reglement'))}."
    lines = [f"{float(x['qty']):g} x {x.get('product_label') or x.get('desc') or 'item'}: {_money(x['total_ttc'])}" for x in i.get("lines") or []]
    return ReadResult("\n".join([head, *lines]), head)


def list_quotes(c, a):
    params, who = _for_party(c, a)
    rows = _rows(c, "/proposals", sortfield="t.rowid", sortorder="DESC", **params)
    name = _names(c)
    lines = [f"{q['ref']}, {name(q['socid'])}, {_money(q['total_ttc'])}, {QUOTE_STATUS.get(_status(q), '?')}" for q in rows[:SHOWN]]
    lines += [q["ref"] for q in rows[SHOWN:]]
    return _listing(f"Quotes{who}", lines, f"No quotes{who}.")


def list_contacts(c, a):
    params, who = _for_party(c, a)
    rows = _rows(c, "/contacts", **params)
    public = [", ".join(x for x in (f"{r.get('firstname') or ''} {r.get('lastname') or ''}".strip(), r.get("poste")) if x) for r in rows]
    full = [", ".join(x for x in (p, r.get("phone_pro") or r.get("phone_mobile"), r.get("email")) if x) for p, r in zip(public, rows, strict=True)]
    out = _listing(f"Contacts{who}", full, f"No contacts{who}.")
    safe = _listing(f"Contacts{who}", public, out.screen)
    return ReadResult(out.screen, safe.spoken, safe.screen)


def list_stock_movements(c, a):
    product = _one(c, "product", a["product"])
    rows = _rows(
        c, "/stockmovements", sqlfilters=f"(t.fk_product:=:{int(product['id'])})", sortfield="t.rowid", sortorder="DESC", limit=min(int(a.get("limit") or SHOWN), MAX_ROWS)
    )
    lines = [f"{_day(m.get('datem'))}: {float(m['qty']):+g}, {m.get('label') or 'no label'}" for m in rows]
    name = product.get("label") or product.get("ref")
    return _listing(f"Stock movements of {name}", lines, f"No stock movements for {name}.")


def list_supplier_orders(c, a):
    params, who = _for_party(c, a, "supplier_name", "supplier")
    rows = _rows(c, "/supplierorders", sortfield="t.rowid", sortorder="DESC", **params)
    name = _names(c)
    lines = [f"{o['ref']}, {name(o['socid'])}, {_money(o['total_ttc'])}, {SUPPLIER_STATUS.get(_status(o), '?')}" for o in rows[:SHOWN]]
    lines += [o["ref"] for o in rows[SHOWN:]]
    return _listing(f"Supplier orders{who}", lines, f"No supplier orders{who}.")


def list_projects(c, a):
    params, who = _for_party(c, a)
    rows = _rows(c, "/projects", **params)
    return _listing(f"Projects{who}", [f"{p['ref']}, {p.get('title') or ''}" for p in rows], f"No projects{who}.")


def list_tasks(c, a):
    params, who = {}, ""
    if a.get("project_reference"):
        project = _by_ref(c, "/projects", a["project_reference"])
        params, who = {"sqlfilters": f"(t.fk_projet:=:{int(project['id'])})"}, f" of {project['ref']}"
    rows = _rows(c, "/tasks", **params)
    return _listing(f"Tasks{who}", [f"{t['ref']}, {t.get('label') or ''}, {float(t.get('progress') or 0):g}% done" for t in rows], f"No tasks{who}.")


def todays_agenda(c, a):
    try:
        day = date.fromisoformat(a["date"]) if a.get("date") else date.today()
    except ValueError:
        raise NeedsAnswer("Which date do you mean?") from None
    flt = f"(t.datep:>=:'{day} 00:00:00') and (t.datep:<=:'{day} 23:59:59')"
    rows = _rows(c, "/agendaevents", sqlfilters=flt, sortfield="t.datep")
    lines = [f"{datetime.fromtimestamp(int(e['datep'])):%H:%M} {e.get('label') or 'event'}" for e in rows]
    return _listing(f"Agenda for {day}", lines, f"Nothing on the agenda for {day}.")


HANDLERS = {
    f.__name__: f
    for f in (
        find_customer,
        get_customer_summary,
        get_product_info,
        check_stock,
        list_open_orders,
        get_order,
        list_unpaid_invoices,
        get_invoice,
        list_quotes,
        list_contacts,
        list_stock_movements,
        list_supplier_orders,
        list_projects,
        list_tasks,
        todays_agenda,
    )
}


def run_read(client: DolibarrClient, tool: str, args: dict) -> ReadResult:
    from .lookup import HANDLERS as LOOKUP  # lookup.py and report.py build on this module
    from .navigate import HANDLERS as NAVIGATE
    from .report import HANDLERS as REPORT

    return {**HANDLERS, **LOOKUP, **REPORT, **NAVIGATE}[tool](client, args)
