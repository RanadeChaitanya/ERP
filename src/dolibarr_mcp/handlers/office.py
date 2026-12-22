"""Bank, payments, warehouses, customer data, merging and the products' own details: what used to need the Dolibarr screen.
Same contract as writes.py: a handler only reads and returns the exact call for commit(). None of these can be undone through this assistant."""

from __future__ import annotations

import re

from ..resolver.users import current_user_id
from .sales import _contact
from .writes import NeedsAnswer, Prepared, Refused, _active_customer, _by_ref, _customer_name, _money, _one, _status, _ts


def _pick(rows: list[dict], text: str, what: str, *fields: str) -> dict:
    """The one row whose label contains the spoken words, or a question that lists the choices."""
    want = (text or "").strip().lower()
    names = lambda r: next((str(r[f]) for f in fields if r.get(f)), "?")
    hits = [r for r in rows if want and want in " ".join(str(r.get(f) or "") for f in fields).lower()]
    if len(hits) != 1:
        raise NeedsAnswer(f"Which {what}: " + ", ".join(names(r) for r in (hits or rows)[:6]) + "?")
    return hits[0]


def _account(c, text: str) -> dict:
    return _pick(c.get("/bankaccounts", limit=50) or [], text, "bank account", "label", "ref")


def _warehouse(c, text: str) -> dict:
    return _pick(c.get("/warehouses", limit=50) or [], text, "warehouse", "label", "ref")


def create_warehouse(c, a):
    name = a["name"].strip()
    if any(name.lower() == str(w.get("label") or w.get("ref")).lower() for w in c.get("/warehouses", limit=100) or []):
        raise Refused(f"There is already a warehouse called {name}.")
    return Prepared("create_warehouse", f"CREATE warehouse {name}.", "POST", "/warehouses", {"label": name, "ref": name, "statut": 1}, done="The warehouse was created.",
                    check=lambda c, out: (c.get(f"/warehouses/{out}") or {}).get("label") == name)


def update_warehouse(c, a):
    w = _warehouse(c, a["warehouse"])
    body = {k: a[k].strip() for k in ("new_name", "description") if a.get(k)}
    if not body:
        raise NeedsAnswer("What should change: its name or its description?")
    body = {("label" if k == "new_name" else k): v for k, v in body.items()}
    return Prepared("update_warehouse", f"CHANGE warehouse {w.get('label') or w['ref']}: " + ", ".join(f"{k} to '{v}'" for k, v in body.items()) + ".", "PUT", f"/warehouses/{w['id']}", body, expect=body,
                    done="The warehouse was changed.")


def create_bank_account(c, a):
    name = a["name"].strip()
    old = c.get("/bankaccounts", limit=50) or []
    if any(name.lower() == str(b["label"]).lower() for b in old):
        raise Refused(f"There is already a bank account called {name}.")
    like = old[0] if old else {}
    ref = re.sub(r"[^A-Z0-9]", "", name.upper())[:12] or "ACCOUNT"
    return Prepared("create_bank_account", f"CREATE bank account {name} in {like.get('currency_code') or 'INR'}.", "POST", "/bankaccounts",
                    {"ref": ref, "label": name, "currency_code": like.get("currency_code") or "INR", "country_id": int(like.get("country_id") or 117), "type": 1},
                    done="The bank account was created.", check=lambda c, out: (c.get(f"/bankaccounts/{out}") or {}).get("label") == name)


def transfer_between_accounts(c, a):
    src, dst = _account(c, a["from_account"]), _account(c, a["to_account"])
    amount = float(a["amount"])
    if src["id"] == dst["id"]:
        raise Refused("The two accounts are the same.")
    if amount <= 0:
        raise NeedsAnswer("How much should be moved?")
    day = a.get("date")
    return Prepared("transfer_between_accounts", f"MOVE {_money(amount)} from {src['label']} to {dst['label']}" + (f" on {day}" if day else "") + ". This cannot be undone through this assistant.", "POST", "/bankaccounts/transfer",
                    {"bankaccount_from_id": int(src["id"]), "bankaccount_to_id": int(dst["id"]), "date": _ts(day), "description": (a.get("description") or "Transfer").strip()[:100],
                     "amount": amount, "amount_to": amount}, value=amount, done="The money was moved.",
                    check=lambda c, out: any(abs(float(x["amount"]) - amount) < 0.01 for x in c.get(f"/bankaccounts/{dst['id']}/lines") or []))


def add_bank_entry(c, a):
    acc, amount = _account(c, a["account"]), float(a["amount"])
    if amount == 0:
        raise NeedsAnswer("What is the amount: positive for money in, negative for money out?")
    day, label = a.get("date"), a["label"].strip()[:100]
    verb = "Money IN" if amount > 0 else "Money OUT"
    return Prepared("add_bank_entry", f"ADD to {acc['label']}: {verb} {_money(abs(amount))}, '{label}'" + (f" on {day}" if day else "") + ".", "POST", f"/bankaccounts/{acc['id']}/lines",
                    {"date": _ts(day), "type": "VIR", "label": label, "amount": amount}, value=abs(amount), done="The entry was added.",
                    check=lambda c, out: any(str(x.get("id")) == str(out) for x in c.get(f"/bankaccounts/{acc['id']}/lines") or []))


def remove_bank_entry(c, a):
    acc = _account(c, a["account"])
    lines = c.get(f"/bankaccounts/{acc['id']}/lines") or []
    want = a["label"].strip().lower()
    hits = [x for x in lines if want in str(x.get("label") or "").lower() and "InitialBankBalance" not in str(x.get("label"))]
    if len(hits) != 1:
        raise NeedsAnswer("Which entry: " + ", ".join(f"'{x.get('label')}' {_money(x.get('amount') or 0)}" for x in (hits or lines)[:6]) + "?")
    line = hits[0]
    if str(line.get("rappro") or "0") not in ("0", "") or line.get("num_releve"):
        raise Refused("That entry is already reconciled with a statement, so it must be changed in Dolibarr.")
    return Prepared("remove_bank_entry", f"DELETE the entry '{line['label']}' ({_money(line['amount'])}) from {acc['label']}. This cannot be undone.", "DELETE", f"/bankaccounts/{acc['id']}/lines/{line['id']}",
                    value=abs(float(line["amount"])), done="The entry was deleted.",
                    check=lambda c, out: not any(str(x.get("id")) == str(line["id"]) for x in c.get(f"/bankaccounts/{acc['id']}/lines") or []))


def set_sales_rep(c, a):
    cust = _active_customer(c, a["customer_name"])
    me = current_user_id(c)
    return Prepared("set_sales_rep", f"MAKE YOU the sales representative of {cust['name']}.", "POST", f"/thirdparties/{cust['id']}/representative/{me}", None, done="You are now the sales representative.",
                    check=lambda c, out: any(str(x.get("id")) == str(me) for x in c.get(f"/thirdparties/{cust['id']}/representatives") or []))


def add_customer_discount(c, a):
    cust, amount = _active_customer(c, a["customer_name"]), float(a["amount"])
    if amount <= 0:
        raise NeedsAnswer("How much is the discount before tax?")
    why = (a.get("reason") or "Discount").strip()[:100]
    tax = 18.0  # shortcut: the demo company's 18 percent rate; read it from the tax setup when that is exposed through MCP
    return Prepared("add_customer_discount", f"GIVE {cust['name']} a fixed discount credit of {_money(amount)} before tax ({why}). It can be used on a later invoice.", "POST", f"/thirdparties/{cust['id']}/fixedamountdiscounts",
                    {"amount": amount, "description": why, "tva_tx": tax, "price_base_type": "HT"}, value=amount * (1 + tax / 100), done="The discount credit was added.",
                    check=lambda c, out: any(abs(float(x["amount_ht"]) - amount) < 0.01 for x in c.get(f"/thirdparties/{cust['id']}/fixedamountdiscounts") or []))


def merge_customers(c, a):
    keep, drop = _active_customer(c, a["keep"]), _active_customer(c, a["merge_into_it"])
    if keep["id"] == drop["id"]:
        raise Refused("That is the same customer twice.")
    return Prepared("merge_customers", f"MERGE {drop['name']} into {keep['name']}: their orders, invoices and contacts move to {keep['name']} and {drop['name']} is deleted. This cannot be undone.", "PUT",
                    f"/thirdparties/{keep['id']}/merge/{drop['id']}", None, done="The customers were merged.",
                    check=lambda c, out: not c.get("/thirdparties", sqlfilters=f"(t.rowid:=:{drop['id']})"))


def mark_order_billed(c, a):
    o = _by_ref(c, "/orders", a["order_reference"])
    if _status(o) not in (1, 2, 3):
        raise Refused(f"{o['ref']} is not confirmed yet.")
    if str(o.get("billed") or o.get("facturee") or "0") == "1":
        raise Refused(f"{o['ref']} is already marked as billed.")
    return Prepared("mark_order_billed", f"MARK order {o['ref']} for {_customer_name(c, o)} as BILLED (no invoice is made).", "POST", f"/orders/{o['id']}/setinvoiced", None, done="The order is marked as billed.",
                    check=lambda c, out: str((lambda r: r.get("billed") or r.get("facturee"))(c.get(f"/orders/{o['id']}") or {})) in ("1", "True"))


ROLES = {"customer": "CUSTOMER", "billing": "BILLING", "shipping": "SHIPPING"}


def assign_contact(c, a):
    o = _by_ref(c, "/orders", a["order_reference"])
    person = _contact(c, a["contact_name"])
    if str(person.get("socid")) != str(o["socid"]):
        raise Refused(f"{person.get('firstname') or ''} {person.get('lastname')} works for a different company than the one on {o['ref']}.".replace("  ", " "))
    role = a.get("role") or "customer"
    return Prepared("assign_contact", f"ADD {(person.get('firstname') or '')} {person.get('lastname')} as the {role} contact on order {o['ref']}.".replace("  ", " "), "POST",
                    f"/orders/{o['id']}/contact/{person['id']}/{ROLES[role]}", {"source": "external"}, done="The contact was added to the order.",
                    check=lambda c, out: bool(c.get(f"/orders/{o['id']}/contacts")))


def update_product(c, a):
    p = c.get(f"/products/{_one(c, 'product', a['product'])['id']}")
    body = {k: a[k].strip() for k in ("new_name", "description") if a.get(k)}
    if not body:
        raise NeedsAnswer("What should change: its name or its description?")
    body = {("label" if k == "new_name" else k): v for k, v in body.items()}
    return Prepared("update_product", f"CHANGE {p['label']} ({p['ref']}): " + ", ".join(f"{k} to '{v}'" for k, v in body.items()) + ".", "PUT", f"/products/{p['id']}", body, expect=body, done="The product was changed.")


HANDLERS = {f.__name__: f for f in (create_warehouse, update_warehouse, create_bank_account, transfer_between_accounts, add_bank_entry, remove_bank_entry, set_sales_rep,
                                    add_customer_discount, merge_customers, mark_order_billed, assign_contact, update_product)}
