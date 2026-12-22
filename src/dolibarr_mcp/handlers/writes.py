"""Executors for the write tools. prepare() only reads and returns the preview plus the exact call; commit() sends it.
Not the policy gate: dolibarr_mcp/policy/gate.py decides whether commit() may be called."""
from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from ..dolibarr.client import DolibarrClient
from ..registry.payments import resolve_method
from ..registry.registry import load_registry
from ..resolver.resolver import resolve
from ..resolver.users import current_user_id

THAT = re.compile(r"(that|this|the last|last|the same|it)( one)?( (quote|proposal|estimate|order|invoice|bill))?")
NOTE_TYPES = {"order": "/orders", "quote": "/proposals", "invoice": "/invoices"}


class NeedsAnswer(Exception):
    """The request cannot be prepared without asking the person. The message is the question."""

    def __init__(self, question: str, choices: list[str] | None = None):
        super().__init__(question)
        self.choices = choices or []


class Refused(Exception):
    """This must not be done (for example the record is in the wrong state). The message tells the person why."""


# A change that has been worked out but NOT sent. `preview` is the sentence the person reads; `method`, `path` and `body`
# are exactly what will be sent if they agree, so what they read and what happens cannot drift apart.
@dataclass
class Prepared:
    tool: str
    preview: str
    method: str
    path: str
    body: dict | None = None
    before: dict = field(default_factory=dict)
    value: float = 0.0  # money at stake, tax included: what R2 caps are measured on
    warnings: list[str] = field(default_factory=list)
    expect: dict | None = None  # values to read back: Dolibarr can ignore a field and still answer "ok"
    verify: tuple[str, str] | None = None  # (record path, line id) when the values live on a line
    undo: dict | None = None  # what "undo that" needs for a change that is not a new record
    done: str = ""  # the message after success
    check: Callable | None = None  # (client, answer) -> True when reading the result back shows it was saved
    open: str = ""  # a Dolibarr page to show after success (relative to its address)


# Small helpers used by every write handler below (and by sales.py and office.py).


# Dolibarr wants dates as Unix timestamps; no day given means today, at noon so a time zone cannot shift the date.
def _ts(day: str | None, hhmm: str = "12:00") -> int:
    return int(datetime.fromisoformat(f"{day or date.today().isoformat()}T{hhmm}").timestamp())


# A spoken name to exactly one record; anything else becomes a question to the person.
def _one(c, kind, text, role="customer") -> dict:
    r = resolve(c, kind, text, role=role)
    if r.status != "ok":
        raise NeedsAnswer(r.question, [c["name"] for c in r.candidates])
    return r.record


def _by_ref(c: DolibarrClient, resource: str, ref: str) -> dict:
    """Exactly one record with this reference. Draft refs look like (PROV12) and Dolibarr rejects parentheses both in
    sqlfilters values and in the URL, so search for the text inside them and require an exact match here."""
    if THAT.fullmatch(ref.strip().lower()):  # "that quote": the last record of this kind the person changed or made in this session
        last = getattr(c, "recent", {}).get(resource)
        if not last:
            raise NeedsAnswer("I don't have one in mind yet. Which one do you mean? Read me its number.")
        return c.get(f"{resource}/{last}")
    want = ref.strip().strip("()").upper()
    safe = "".join(ch for ch in want if ch.isalnum() or ch in "-_/")
    rows = c.get(resource, sqlfilters=f"(t.ref:like:'%{safe}%')", limit=50) or [] if safe else []
    hits = [r for r in rows if r["ref"].strip("()").upper() == want]
    if len(hits) != 1:
        raise NeedsAnswer(f"I could not find {ref}. Can you read me the number again?")
    return c.get(f"{resource}/{hits[0]['id']}")


def _status(rec: dict) -> int:
    return int(rec.get("status", rec.get("statut")))


def _money(x) -> str:
    return f"{float(x):,.2f}"


def _party(rec: dict) -> str:
    return f"{rec['name']} ({rec.get('town') or 'no town'})"


def _active_customer(c, text: str, role: str = "customer") -> dict:
    cust = _one(c, "thirdparty", text, role=role)
    if str(cust.get("status", "1")) == "0":
        raise Refused(f"{cust['name']} is closed. Use the normal Dolibarr screen.")
    return cust


def _lines(c, items, buying=False):
    """(order lines, words for the preview, total with tax, stock warnings)."""
    out, words, total, warnings = [], [], 0.0, []
    for it in items:
        p = c.get(f"/products/{_one(c, 'product', it['product'])['id']}")
        if it["quantity"] <= 0:
            raise NeedsAnswer("How many units?")
        price = float((p.get("cost_price") if buying else None) or p.get("price") or 0)
        tax = float(p.get("tva_tx") or 0)
        out.append({"fk_product": int(p["id"]), "qty": it["quantity"], "subprice": price, "tva_tx": tax, "product_type": int(p.get("type") or 0)})
        words.append(f"{it['quantity']} x {p['label']} ({p.get('ref')}) at {_money(price)}")
        total += it["quantity"] * price * (1 + tax / 100)
        stock = p.get("stock_reel")
        if not buying and str(p.get("type")) == "0" and stock is not None and float(stock) < it["quantity"]:
            warnings.append(f"Only {float(stock):g} of {p['label']} in stock.")
    return out, "; ".join(words), total, warnings


def _not_past(day: str | None):
    if day and date.fromisoformat(day) < date.today():
        raise NeedsAnswer(f"{day} is in the past. Which date did you mean?")


def create_draft_order(c, a):
    cust = _active_customer(c, a["customer_name"]); _not_past(a.get("delivery_date"))
    lines, words, total, warnings = _lines(c, a["lines"])
    limit = float(cust.get("outstanding_limit") or 0)
    if limit and total > limit:
        warnings.append(f"This order alone is above the customer's credit limit of {_money(limit)}.")
    body = {"socid": int(cust["id"]), "date": _ts(None), "lines": lines}
    if a.get("delivery_date"):
        body["delivery_date"] = _ts(a["delivery_date"])
    if a.get("customer_reference"):
        body["ref_client"] = a["customer_reference"]
    return Prepared("create_draft_order", f"Create a DRAFT order for {_party(cust)}: {words}. Total with tax {_money(total)}. Delivery {a.get('delivery_date') or 'not set'}.", "POST", "/orders", body, value=total, warnings=warnings)


def create_draft_quote(c, a):
    cust = _active_customer(c, a["customer_name"]); _not_past(a.get("valid_until"))
    lines, words, total, warnings = _lines(c, a["lines"])
    valid = a.get("valid_until") or (date.today() + timedelta(days=30)).isoformat()
    body = {"socid": int(cust["id"]), "date": _ts(None), "duree_validite": (date.fromisoformat(valid) - date.today()).days, "lines": lines}
    return Prepared("create_draft_quote", f"Create a DRAFT quote for {_party(cust)}: {words}. Total with tax {_money(total)}. Valid until {valid}.", "POST", "/proposals", body, value=total, warnings=warnings)


def create_agenda_event(c, a):
    day, _, clock = a["start"].partition(" "); _not_past(day)
    start = _ts(day, clock or "10:00"); minutes = a.get("duration_minutes", 60); kind = a.get("event_type", "meeting")
    body = {"label": a["title"], "type_code": {"call": "AC_TEL", "meeting": "AC_RDV", "visit": "AC_RDV", "task": "AC_OTH"}[kind],
            "datep": start, "datef": start + minutes * 60, "userownerid": current_user_id(c), "percentage": -1}
    who = ""
    if a.get("customer_name"):
        cust = _one(c, "thirdparty", a["customer_name"]); body["socid"] = int(cust["id"]); who = f" with {_party(cust)}"
    return Prepared("create_agenda_event", f"Add a {kind} '{a['title']}' on {a['start']} for {minutes} minutes{who}.", "POST", "/agendaevents", body)


def add_note_to_record(c, a):
    if a["record_type"] not in NOTE_TYPES:
        raise Refused("Notes through this assistant are only for draft orders, quotes and invoices.")
    text = a["note_text"].strip()
    if not text:
        raise NeedsAnswer("What should the note say?")
    rec = _by_ref(c, NOTE_TYPES[a["record_type"]], a["record_reference"])
    if _status(rec) != 0:
        raise Refused(f"{rec['ref']} is not a draft, so I cannot change its note. Use the normal Dolibarr screen.")
    old = rec.get("note_private") or ""
    new = f"{old}\n{text}" if old else text
    return Prepared("add_note_to_record", f"Add this private note to {a['record_type']} {rec['ref']}: \"{text}\"\nBefore: {old or '(empty)'}\nAfter: {new}",
                    "PUT", f"{NOTE_TYPES[a['record_type']]}/{rec['id']}", {"note_private": new}, {"note_private": old})


def create_contact(c, a):
    cust = _active_customer(c, a["customer_name"], role="any")
    body = {"socid": int(cust["id"]), "lastname": a["last_name"], "firstname": a.get("first_name", ""), "phone_pro": a.get("phone", ""), "email": a.get("email", "")}
    name = f"{body['firstname']} {body['lastname']}".strip()
    return Prepared("create_contact", f"Save contact {name} at {_party(cust)}: phone {body['phone_pro'] or '-'}, email {body['email'] or '-'}.", "POST", "/contacts", body)


def create_task(c, a):
    proj = _by_ref(c, "/projects", a["project_reference"]); _not_past(a.get("due_date"))
    body = {"ref": f"TK-{int(datetime.now().timestamp() * 1000)}", "label": a["title"], "fk_project": int(proj["id"])}
    if a.get("due_date"):
        body["date_end"] = _ts(a["due_date"])
    return Prepared("create_task", f"Add task '{a['title']}' to project {proj['ref']} ({proj.get('title') or 'no title'}), due {a.get('due_date') or 'not set'}.", "POST", "/tasks", body)


def create_draft_supplier_order(c, a):
    sup = _one(c, "thirdparty", a["supplier_name"], role="supplier")
    lines, words, total, _ = _lines(c, a["lines"], buying=True)
    return Prepared("create_draft_supplier_order", f"Create a DRAFT purchase order to {_party(sup)}: {words}. Total with tax {_money(total)}.", "POST", "/supplierorders",
                    {"socid": int(sup["id"]), "date": _ts(None), "lines": lines}, value=total)


def _customer_name(c, rec) -> str:
    return c.get(f"/thirdparties/{rec['socid']}")["name"]


def validate_order(c, a):
    o = _by_ref(c, "/orders", a["order_reference"])
    if _status(o) != 0:
        raise Refused(f"{o['ref']} is not a draft.")
    return Prepared("validate_order", f"CONFIRM order {o['ref']} for {_customer_name(c, o)}: total {_money(o['total_ttc'])}. This fixes the order and may reserve stock.",
                    "POST", f"/orders/{o['id']}/validate", {"idwarehouse": 0, "notrigger": 0}, value=float(o["total_ttc"]))


def create_invoice_from_order(c, a):
    o = _by_ref(c, "/orders", a["order_reference"])
    if _status(o) < 1:
        raise Refused(f"{o['ref']} is not confirmed yet. Confirm the order first.")
    return Prepared("create_invoice_from_order", f"Create an invoice from order {o['ref']} for {_customer_name(c, o)}: total {_money(o['total_ttc'])}.",
                    "POST", f"/invoices/createfromorder/{o['id']}", value=float(o["total_ttc"]))


def validate_invoice(c, a):
    inv = _by_ref(c, "/invoices", a["invoice_reference"])
    if _status(inv) != 0:
        raise Refused(f"{inv['ref']} is not a draft.")
    return Prepared("validate_invoice", f"VALIDATE invoice {inv['ref']} for {_customer_name(c, inv)}: total {_money(inv['total_ttc'])}. This fixes the invoice and cannot be undone.",
                    "POST", f"/invoices/{inv['id']}/validate", {"idwarehouse": 0, "notrigger": 0}, value=float(inv["total_ttc"]))


def record_payment(c, a):
    inv = _by_ref(c, "/invoices", a["invoice_reference"])
    if _status(inv) != 1 or str(inv.get("paye")) == "1":
        raise Refused(f"{inv['ref']} is not an unpaid invoice.")
    method = resolve_method(a["payment_method"])
    if method.status != "ok":
        raise NeedsAnswer(method.question)
    balance = float(inv.get("remaintopay") if inv.get("remaintopay") is not None else inv["total_ttc"])
    amount = float(a["amount"])
    if amount <= 0 or amount > balance + 0.005:
        raise Refused(f"The amount {_money(amount)} is more than the balance {_money(balance)} on {inv['ref']}.")
    # the payments endpoint always pays the whole balance, so a part payment goes through paymentsdistributed
    accounts = c.get("/bankaccounts", limit=20) or []
    want = (a.get("bank_account") or "").lower()
    hits = [b for b in accounts if want and want in b["label"].lower()]
    if len(hits) != 1:
        raise NeedsAnswer("Which bank account received it: " + " or ".join(b["label"] for b in accounts) + "?")
    day = a.get("payment_date") or date.today().isoformat()
    common = {"datepaye": _ts(day), "paymentid": method.payment_id, "accountid": int(hits[0]["id"]),
              "closepaidinvoices": "yes" if abs(amount - balance) < 0.005 else "no"}
    body = {"arrayofamounts": {str(inv["id"]): {"amount": f"{amount:.2f}", "multicurrency_amount": ""}}, **common}
    payer = _customer_name(c, inv)
    drawer = ""
    if method.method == "cheque":  # Dolibarr refuses a cheque without the drawer's name
        body["chqemetteur"] = payer
        drawer = f" Cheque drawer: {payer}."
    return Prepared("record_payment", f"Record a payment of {_money(amount)} by {method.method} on {day} against invoice {inv['ref']} ({payer}) into {hits[0]['label']}.{drawer}",
                    "POST", "/invoices/paymentsdistributed", body, {"invoice_id": inv["id"], "balance": balance}, value=amount)


def create_order_from_quote(c, a):
    q = _by_ref(c, "/proposals", a["quote_reference"])
    status = _status(q)
    if status == 3:
        raise Refused(f"{q['ref']} was declined by the customer.")
    if status not in (2, 4):  # accepted (signed) or already billed; the guide says an order follows acceptance, so this is enforced here too
        raise Refused(f"{q['ref']} is not accepted yet. Validate it and mark it accepted first.")
    return Prepared("create_order_from_quote", f"Create a DRAFT order from quote {q['ref']} for {_customer_name(c, q)}: total {_money(q['total_ttc'])}.",
                    "POST", f"/orders/createfromproposal/{q['id']}", value=float(q["total_ttc"]))


HANDLERS = {f.__name__: f for f in (create_draft_order, create_draft_quote, create_agenda_event, add_note_to_record, create_contact, create_task,
                                    create_draft_supplier_order, create_order_from_quote, validate_order, create_invoice_from_order, validate_invoice, record_payment)}


def read_back(client: DolibarrClient, read: str, line: str | None) -> dict:
    """The record, or one line of it, as Dolibarr has it now."""
    rec = client.get(read) or {}
    return rec if line is None else next((x for x in rec.get("lines") or [] if str(x.get("id")) == line), {})


def same(rec: dict, values: dict) -> bool:
    def norm(v):
        try:
            return round(float(v), 4)
        except (TypeError, ValueError):
            return str(v or "").replace("\r\n", "\n")

    return all(norm(rec.get(k)) == norm(v) for k, v in values.items())


def prepare(client: DolibarrClient, tool: str, args: dict) -> Prepared:
    load_registry().get(tool)  # unknown tool names fail here
    from .office import HANDLERS as OFFICE
    from .sales import HANDLERS as SALES  # sales.py builds on this module

    return {**HANDLERS, **SALES, **OFFICE}[tool](client, args)


def commit(client: DolibarrClient, p: Prepared):
    out = client.request(p.method, p.path, p.body)
    if p.tool == "add_note_to_record":
        saved = client.get(p.path).get("note_private") or ""
        if saved.replace("\r\n", "\n") != p.body["note_private"]:
            raise Refused("Dolibarr did not save the note as expected. Nothing else was changed; check the record.")
    if p.check and not p.check(client, out):
        raise Refused("Dolibarr did not save the change as expected. Check the record.")
    if p.expect and not same(read_back(client, *(p.verify or (p.path, None))), p.expect):
        raise Refused("Dolibarr did not save the change as expected. Check the record.")
    return out
