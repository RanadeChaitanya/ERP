"""The rest of the sales flow: customers, products, document lines, quote and order states, and the few deletes.
Same contract as writes.py: everything here only reads and returns the exact call for commit()."""

from __future__ import annotations

from datetime import datetime

from .writes import NeedsAnswer, Prepared, Refused, _by_ref, _customer_name, _money, _not_past, _one, _party, _status, _ts

# record_type -> (list path, words). Only these can be deleted, and documents only while they are drafts.
DOCUMENTS = {"order": "/orders", "quote": "/proposals", "invoice": "/invoices"}
LINED = {"order": "/orders", "quote": "/proposals"}


def _matching(c, path: str, field: str, text: str, what: str) -> dict:
    """Exactly one contact or calendar entry whose field contains the words, or a question."""
    safe = "".join(ch for ch in text if ch.isalnum() or ch in " -_").strip()
    rows = c.get(path, sqlfilters=f"(t.{field}:like:'%{safe}%')", limit=10) or [] if safe else []
    if not rows:
        raise NeedsAnswer(f"I could not find a {what} called {text}.")
    if len(rows) > 1:
        names = [f"{r.get('firstname') or ''} {r.get(field) or ''}".strip() for r in rows][:5]
        raise NeedsAnswer(f"I found {len(rows)} {what}s: {', '.join(names)}. Say the full name.")
    return rows[0]


def _contact(c, name: str) -> dict:
    return _matching(c, "/contacts", "lastname", name.split()[-1], "contact")


def _person(rec: dict) -> str:
    return f"{rec.get('firstname') or ''} {rec.get('lastname') or ''}".strip()


def _changes(rec: dict, wanted: dict) -> tuple[dict, dict, str]:
    """(body to send, previous values, words) for the fields that really differ. wanted: field -> (value, label)."""
    body, before, words = {}, {}, []
    for field, (value, label) in wanted.items():
        if value is None or str(value) == "":
            continue
        old = rec.get(field) or ""
        if str(old) == str(value):
            continue
        body[field], before[field] = value, old
        words.append(f"{label} from {old or '(empty)'} to {value}")
    if not body:
        raise NeedsAnswer("What should change, and to what?")
    return body, before, ", ".join(words)


def _update(tool: str, preview: str, path: str, body: dict, before: dict, done: str, value: float = 0.0) -> Prepared:
    undo = {"read": path, "line": None, "before": before, "after": body}
    return Prepared(tool, preview, "PUT", path, body, value=value, expect=body, undo=undo, done=done)


def create_customer(c, a):
    name = a["name"].strip()
    safe = name.replace("'", " ").replace("(", " ").replace(")", " ")
    if c.get("/thirdparties", sqlfilters=f"(t.nom:=:'{safe}')", limit=1):
        raise Refused(f"A company called {name} already exists.")
    body = {"name": name, "client": 1, "code_client": -1, "town": a.get("town", ""), "phone": a.get("phone", ""), "email": a.get("email", "")}
    return Prepared("create_customer", f"Create a new customer {name}: town {body['town'] or '-'}, phone {body['phone'] or '-'}, email {body['email'] or '-'}.",
                    "POST", "/thirdparties", body)


def update_customer(c, a):
    cust = c.get(f"/thirdparties/{_one(c, 'thirdparty', a['customer_name'])['id']}")
    body, before, words = _changes(cust, {f: (a.get(f), f) for f in ("phone", "email", "town", "address")})
    return _update("update_customer", f"Change customer {_party(cust)}: {words}.", f"/thirdparties/{cust['id']}", body, before, "The customer was updated.")


def update_contact(c, a):
    who = _contact(c, a["contact_name"])
    body, before, words = _changes(who, {"phone_pro": (a.get("phone"), "phone"), "email": (a.get("email"), "email")})
    return _update("update_contact", f"Change contact {_person(who)}: {words}.", f"/contacts/{who['id']}", body, before, "The contact was updated.")


def create_product(c, a):
    name = a["name"].strip()
    safe = name.replace("'", " ").replace("(", " ").replace(")", " ")
    if c.get("/products", sqlfilters=f"(t.label:=:'{safe}')", limit=1):
        raise Refused(f"A product called {name} already exists.")
    price, tax = float(a["price"]), float(a["tax_percent"])
    if price < 0 or not 0 <= tax <= 100:
        raise NeedsAnswer("What are the price before tax and the tax percent?")
    service = a.get("kind") == "service"
    body = {"ref": f"VP-{int(datetime.now().timestamp())}", "label": name, "price": price, "tva_tx": tax, "price_base_type": "HT",
            "type": 1 if service else 0, "status": 1, "status_buy": 1}
    return Prepared("create_product", f"Create a new {'service' if service else 'product'} {name}: price {_money(price)} before tax, tax {tax:g}%.",
                    "POST", "/products", body)


def update_product_price(c, a):
    p = c.get(f"/products/{_one(c, 'product', a['product'])['id']}")
    price, old = float(a["price"]), float(p.get("price") or 0)
    if price <= 0:
        raise NeedsAnswer("What should the new price before tax be?")
    if abs(price - old) < 0.005:
        raise Refused(f"The price of {p['label']} is already {_money(old)}.")
    return _update("update_product_price", f"Change the price of {p['label']} ({p['ref']}) from {_money(old)} to {_money(price)} before tax.",
                   f"/products/{p['id']}", {"price": price}, {"price": old}, "The price was changed.")


def _draft(c, kind: str, ref: str, paths: dict = LINED) -> dict:
    if kind not in paths:
        raise Refused("That is only possible for " + " or ".join(paths) + " records.")
    rec = _by_ref(c, paths[kind], ref)
    if _status(rec) != 0:
        raise Refused(f"{rec['ref']} is not a draft, so it cannot be changed. Use the normal Dolibarr screen.")
    return rec


def _line_of(c, rec: dict, product: str) -> tuple[dict, dict]:
    """The one line of the record that is for this product."""
    p = _one(c, "product", product)
    hits = [x for x in rec.get("lines") or [] if str(x.get("fk_product")) == str(p["id"])]
    if len(hits) != 1:
        raise NeedsAnswer(f"{rec['ref']} has {len(hits) or 'no'} lines for {p.get('name') or product}. Which product line do you mean?")
    return hits[0], p


def add_line(c, a):
    kind = a["record_type"]
    rec = _draft(c, kind, a["record_reference"])
    p = c.get(f"/products/{_one(c, 'product', a['product'])['id']}")
    qty, price, tax = a["quantity"], float(p.get("price") or 0), float(p.get("tva_tx") or 0)
    if qty <= 0:
        raise NeedsAnswer("How many units?")
    lines = f"{LINED[kind]}/{rec['id']}/lines"
    path = lines[:-1] if kind == "quote" else lines  # for quotes "/lines" takes a whole array; one line goes to "/line"
    body = {"fk_product": int(p["id"]), "qty": qty, "subprice": price, "tva_tx": tax, "product_type": int(p.get("type") or 0), "desc": ""}
    undo = {"read": f"{LINED[kind]}/{rec['id']}", "line": None, "new_line": lines, "before": None, "after": None}
    total = qty * price * (1 + tax / 100)
    return Prepared("add_line", f"Add to {kind} {rec['ref']} for {_customer_name(c, rec)}: {qty} x {p['label']} at {_money(price)} ({_money(total)} with tax).",
                    "POST", path, body, value=total, undo=undo, done="The line was added.")


def _line_body(line: dict, qty, price) -> dict:
    """Dolibarr's order update blanks any field not sent, so the whole line goes back."""
    keep = ("desc", "label", "remise_percent", "tva_tx", "localtax1_tx", "localtax2_tx", "product_type", "date_start", "date_end", "fk_fournprice",
            "pa_ht", "special_code", "fk_unit", "rang", "info_bits")
    return {**{k: line.get(k) for k in keep if line.get(k) is not None}, "qty": qty, "subprice": price}


def change_line(c, a):
    kind = a["record_type"]
    rec = _draft(c, kind, a["record_reference"])
    line, p = _line_of(c, rec, a["product"])
    old_qty, old_price = float(line["qty"]), float(line["subprice"])
    qty = float(a["quantity"]) if a.get("quantity") is not None else old_qty
    price = float(a["price"]) if a.get("price") is not None else old_price
    if qty <= 0 or price < 0:
        raise NeedsAnswer("What should the quantity or the price be?")
    if qty == old_qty and price == old_price:
        raise NeedsAnswer("What should change on that line: the quantity or the price?")
    path = f"{LINED[kind]}/{rec['id']}/lines/{line['id']}"
    after = {"qty": qty, "subprice": price}
    undo = {"read": f"{LINED[kind]}/{rec['id']}", "line": str(line["id"]), "before": _line_body(line, old_qty, old_price), "after": after}
    return Prepared("change_line", f"Change {kind} {rec['ref']} for {_customer_name(c, rec)}, line {p.get('name') or a['product']}: "
                                   f"{old_qty:g} at {_money(old_price)} becomes {qty:g} at {_money(price)}.",
                    "PUT", path, _line_body(line, qty, price), value=qty * price, undo=undo, done="The line was changed.",
                    expect=after, verify=(f"{LINED[kind]}/{rec['id']}", str(line["id"])))


def reschedule_event(c, a):
    ev = _matching(c, "/agendaevents", "label", a["title"], "calendar entry")
    day, _, clock = a["start"].partition(" ")
    _not_past(day)
    old = datetime.fromtimestamp(int(ev["datep"]))
    start = _ts(day, clock or old.strftime("%H:%M"))
    length = int(ev.get("datef") or ev["datep"]) - int(ev["datep"])
    body = {"datep": start, "datef": start + length}
    before = {"datep": int(ev["datep"]), "datef": int(ev.get("datef") or ev["datep"])}
    return _update("reschedule_event", f"Move '{ev['label']}' from {old:%Y-%m-%d %H:%M} to {datetime.fromtimestamp(start):%Y-%m-%d %H:%M}.",
                   f"/agendaevents/{ev['id']}", body, before, "The calendar entry was moved.")


def validate_quote(c, a):
    q = _by_ref(c, "/proposals", a["quote_reference"])
    if _status(q) != 0:
        raise Refused(f"{q['ref']} is not a draft.")
    return Prepared("validate_quote", f"VALIDATE quote {q['ref']} for {_customer_name(c, q)}: total {_money(q['total_ttc'])}. This fixes the quote.",
                    "POST", f"/proposals/{q['id']}/validate", {"notrigger": 0}, value=float(q["total_ttc"]), done="The quote is validated.")


def close_quote(c, a):
    q = _by_ref(c, "/proposals", a["quote_reference"])
    if _status(q) != 1:
        raise Refused(f"{q['ref']} is not waiting for the customer's answer. A draft quote must be validated first.")
    accepted = a["outcome"] == "accepted"
    return Prepared("close_quote", f"Mark quote {q['ref']} for {_customer_name(c, q)} ({_money(q['total_ttc'])}) as {a['outcome'].upper()} by the customer.",
                    "POST", f"/proposals/{q['id']}/close", {"status": 2 if accepted else 3, "notrigger": 0}, value=float(q["total_ttc"]),
                    done=f"The quote is marked {a['outcome']}.")


def close_order(c, a):
    o = _by_ref(c, "/orders", a["order_reference"])
    if _status(o) not in (1, 2):
        raise Refused(f"{o['ref']} is not a confirmed, open order.")
    return Prepared("close_order", f"Mark order {o['ref']} for {_customer_name(c, o)} ({_money(o['total_ttc'])}) as DELIVERED and close it.",
                    "POST", f"/orders/{o['id']}/close", {"notrigger": 0}, value=float(o["total_ttc"]), done="The order is closed as delivered.")


def delete_record(c, a):
    kind, ref = a["record_type"], a["record_reference"]
    if kind in DOCUMENTS:
        rec = _draft(c, kind, ref, DOCUMENTS)
        words = f"draft {kind} {rec['ref']} for {_customer_name(c, rec)} ({_money(rec['total_ttc'])})"
        path, value = f"{DOCUMENTS[kind]}/{rec['id']}", float(rec["total_ttc"])
    elif kind == "contact":
        rec = _contact(c, ref)
        words, path, value = f"contact {_person(rec)}", f"/contacts/{rec['id']}", 0.0
    elif kind == "calendar entry":
        rec = _matching(c, "/agendaevents", "label", ref, "calendar entry")
        words, path, value = f"calendar entry '{rec['label']}' on {datetime.fromtimestamp(int(rec['datep'])):%Y-%m-%d %H:%M}", f"/agendaevents/{rec['id']}", 0.0
    else:
        raise Refused("By voice I can delete only draft orders, quotes and invoices, contacts and calendar entries.")
    return Prepared("delete_record", f"DELETE {words}. This cannot be undone.", "DELETE", path, value=value, done="Deleted.")


def remove_line(c, a):
    kind = a["record_type"]
    rec = _draft(c, kind, a["record_reference"])
    line, p = _line_of(c, rec, a["product"])
    return Prepared("remove_line", f"REMOVE from {kind} {rec['ref']} for {_customer_name(c, rec)}: {float(line['qty']):g} x {p.get('name') or a['product']}. "
                                   "This cannot be undone.",
                    "DELETE", f"{LINED[kind]}/{rec['id']}/lines/{line['id']}", value=float(line.get("total_ttc") or 0), done="The line was removed.")


HANDLERS = {f.__name__: f for f in (create_customer, update_customer, update_contact, create_product, update_product_price, add_line, change_line,
                                    reschedule_event, validate_quote, close_quote, close_order, delete_record, remove_line)}
