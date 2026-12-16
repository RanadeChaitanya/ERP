"""Executors for the write tools. prepare() only reads and returns the preview plus the exact call; commit() sends it.
Not the policy gate: rights, role and value caps are checked by the gate before commit (not built yet)."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

from ..dolibarr.client import DolibarrClient
from ..registry.payments import resolve_method
from ..registry.registry import load_registry
from ..resolver.resolver import resolve
from ..resolver.users import current_user_id

NOTE_TYPES = {"order": "/orders", "quote": "/proposals", "invoice": "/invoices"}


class NeedsAnswer(Exception):
    """The request cannot be prepared without asking the person. The message is the question."""

    def __init__(self, question: str, choices: list[str] | None = None):
        super().__init__(question)
        self.choices = choices or []


class Refused(Exception):
    pass


@dataclass
class Prepared:
    tool: str
    preview: str
    method: str
    path: str
    body: dict | None = None
    before: dict = field(default_factory=dict)


def _ts(day: str | None, hhmm: str = "12:00") -> int:
    return int(datetime.fromisoformat(f"{day or date.today().isoformat()}T{hhmm}").timestamp())


def _one(c, kind, text, role="customer") -> dict:
    r = resolve(c, kind, text, role=role)
    if r.status != "ok":
        raise NeedsAnswer(r.question, [c["name"] for c in r.candidates])
    return r.record


def _by_ref(c: DolibarrClient, resource: str, ref: str) -> dict:
    """Exactly one record with this reference. Draft refs look like (PROV12) and Dolibarr rejects parentheses both in
    sqlfilters values and in the URL, so search for the text inside them and require an exact match here."""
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


def _lines(c, items, buying=False):
    out, words = [], []
    for it in items:
        p = c.get(f"/products/{_one(c, 'product', it['product'])['id']}")
        if it["quantity"] <= 0:
            raise NeedsAnswer("How many units?")
        price = (p.get("cost_price") if buying else None) or p.get("price") or 0
        out.append({"fk_product": int(p["id"]), "qty": it["quantity"], "subprice": float(price), "tva_tx": float(p.get("tva_tx") or 0),
                    "product_type": int(p.get("type") or 0)})
        words.append(f"{it['quantity']} x {p['label']}")
    return out, ", ".join(words)


def _not_past(day: str | None):
    if day and date.fromisoformat(day) < date.today():
        raise NeedsAnswer(f"{day} is in the past. Which date did you mean?")


def create_draft_order(c, a):
    cust = _one(c, "thirdparty", a["customer_name"]); _not_past(a.get("delivery_date"))
    lines, words = _lines(c, a["lines"])
    body = {"socid": int(cust["id"]), "date": _ts(None), "lines": lines}
    if a.get("delivery_date"):
        body["delivery_date"] = _ts(a["delivery_date"])
    if a.get("customer_reference"):
        body["ref_client"] = a["customer_reference"]
    return Prepared("create_draft_order", f"Create a DRAFT order for {cust['name']} ({cust.get('town') or '-'}): {words}. Delivery {a.get('delivery_date') or 'not set'}.", "POST", "/orders", body)


def create_draft_quote(c, a):
    cust = _one(c, "thirdparty", a["customer_name"]); _not_past(a.get("valid_until"))
    lines, words = _lines(c, a["lines"])
    valid = a.get("valid_until") or (date.today() + timedelta(days=30)).isoformat()
    body = {"socid": int(cust["id"]), "date": _ts(None), "duree_validite": (date.fromisoformat(valid) - date.today()).days, "lines": lines}
    return Prepared("create_draft_quote", f"Create a DRAFT quote for {cust['name']} ({cust.get('town') or '-'}): {words}. Valid until {valid}.", "POST", "/proposals", body)


def create_agenda_event(c, a):
    day, _, clock = a["start"].partition(" "); _not_past(day)
    start = _ts(day, clock or "10:00"); minutes = a.get("duration_minutes", 60); kind = a.get("event_type", "meeting")
    body = {"label": a["title"], "type_code": {"call": "AC_TEL", "meeting": "AC_RDV", "visit": "AC_RDV", "task": "AC_OTH"}[kind],
            "datep": start, "datef": start + minutes * 60, "userownerid": current_user_id(c), "percentage": -1}
    who = ""
    if a.get("customer_name"):
        cust = _one(c, "thirdparty", a["customer_name"]); body["socid"] = int(cust["id"]); who = f" with {cust['name']}"
    return Prepared("create_agenda_event", f"Add a {kind} '{a['title']}' on {a['start']} for {minutes} minutes{who}.", "POST", "/agendaevents", body)


def add_note_to_record(c, a):
    if a["record_type"] not in NOTE_TYPES:
        raise Refused("Notes by voice are only for draft orders, quotes and invoices.")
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
    cust = _one(c, "thirdparty", a["customer_name"], role="any")
    body = {"socid": int(cust["id"]), "lastname": a["last_name"], "firstname": a.get("first_name", ""), "phone_pro": a.get("phone", ""), "email": a.get("email", "")}
    name = f"{body['firstname']} {body['lastname']}".strip()
    return Prepared("create_contact", f"Save contact {name} at {cust['name']}: phone {body['phone_pro'] or '-'}, email {body['email'] or '-'}.", "POST", "/contacts", body)


def create_task(c, a):
    proj = _by_ref(c, "/projects", a["project_reference"]); _not_past(a.get("due_date"))
    body = {"ref": f"TK-{int(datetime.now().timestamp() * 1000)}", "label": a["title"], "fk_project": int(proj["id"])}
    if a.get("due_date"):
        body["date_end"] = _ts(a["due_date"])
    return Prepared("create_task", f"Add task '{a['title']}' to project {proj['ref']}, due {a.get('due_date') or 'not set'}.", "POST", "/tasks", body)


def create_draft_supplier_order(c, a):
    sup = _one(c, "thirdparty", a["supplier_name"], role="supplier")
    lines, words = _lines(c, a["lines"], buying=True)
    return Prepared("create_draft_supplier_order", f"Create a DRAFT purchase order to {sup['name']}: {words}.", "POST", "/supplierorders",
                    {"socid": int(sup["id"]), "date": _ts(None), "lines": lines})


def _customer_name(c, rec) -> str:
    return c.get(f"/thirdparties/{rec['socid']}")["name"]


def validate_order(c, a):
    o = _by_ref(c, "/orders", a["order_reference"])
    if _status(o) != 0:
        raise Refused(f"{o['ref']} is not a draft.")
    return Prepared("validate_order", f"CONFIRM order {o['ref']} for {_customer_name(c, o)}: total {_money(o['total_ttc'])}. This fixes the order and may reserve stock.",
                    "POST", f"/orders/{o['id']}/validate", {"idwarehouse": 0, "notrigger": 0})


def create_invoice_from_order(c, a):
    o = _by_ref(c, "/orders", a["order_reference"])
    if _status(o) < 1:
        raise Refused(f"{o['ref']} is not confirmed yet. Confirm the order first.")
    return Prepared("create_invoice_from_order", f"Create an invoice from order {o['ref']} for {_customer_name(c, o)}: total {_money(o['total_ttc'])}.",
                    "POST", f"/invoices/createfromorder/{o['id']}")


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
                    "POST", "/invoices/paymentsdistributed", body, {"invoice_id": inv["id"], "balance": balance})


def create_order_from_quote(c, a):
    q = _by_ref(c, "/proposals", a["quote_reference"])
    if _status(q) == 3:
        raise Refused(f"{q['ref']} was declined by the customer.")
    return Prepared("create_order_from_quote", f"Create a DRAFT order from quote {q['ref']} for {_customer_name(c, q)}: total {_money(q['total_ttc'])}.",
                    "POST", f"/orders/createfromproposal/{q['id']}")


HANDLERS = {f.__name__: f for f in (create_draft_order, create_draft_quote, create_agenda_event, add_note_to_record, create_contact, create_task,
                                    create_draft_supplier_order, create_order_from_quote, validate_order, create_invoice_from_order, record_payment)}


def prepare(client: DolibarrClient, tool: str, args: dict) -> Prepared:
    load_registry().get(tool)  # unknown tool names fail here
    return HANDLERS[tool](client, args)


def commit(client: DolibarrClient, p: Prepared):
    out = client.request(p.method, p.path, p.body)
    if p.tool == "add_note_to_record":
        saved = client.get(p.path).get("note_private") or ""
        if saved.replace("\r\n", "\n") != p.body["note_private"]:
            raise Refused("Dolibarr did not save the note as expected. Nothing else was changed; check the record.")
    return out
