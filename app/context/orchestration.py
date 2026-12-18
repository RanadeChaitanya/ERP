"""The orchestration chunk: written by code for each request. It ties the chosen chunks together: how the areas connect, in what order
Dolibarr allows the steps, and what is true right now (the last records made or changed, the screen the person is on)."""
from __future__ import annotations

# (from, to, condition). Only edges between chunks that are in play are shown.
EDGES = [
    ("customers", "quotes", "a quote needs a customer"),
    ("customers", "orders", "an order needs a customer"),
    ("products_stock", "quotes", "quote lines are products"),
    ("products_stock", "orders", "order lines are products; making an order does not change stock"),
    ("quotes", "orders", "only a validated AND accepted quote can become an order"),
    ("orders", "invoices_payments", "only a confirmed order can be invoiced; the invoice is a draft until validated"),
    ("invoices_payments", "bank_cash", "a payment goes into a bank account; only a validated unpaid invoice takes a payment"),
    ("quotes", "documents_pdf", "a PDF can be made of a quote; emailing is finished on screen"),
    ("orders", "documents_pdf", "a PDF can be made of an order; emailing is finished on screen"),
    ("invoices_payments", "documents_pdf", "a PDF can be made of an invoice; emailing is finished on screen"),
    ("customers", "agenda_tasks", "visits and calls are booked against a customer"),
    ("products_stock", "purchasing_screen_only", "more stock is bought with a supplier order, done on screen"),
]
# (applies when all these chunks are in play, the rule). The first line of each is the one that fixes the validate-then-note mistake.
RULES = [
    ({"quotes"}, "Notes and line changes on a quote must come BEFORE it is validated; after validation they are refused. If the request says validate first and then add a note, do the note first."),
    ({"orders"}, "Notes and line changes on an order must come BEFORE it is confirmed. Making an order from a quote needs the quote validated and accepted first."),
    ({"invoices_payments"}, "Notes and line changes on an invoice must come BEFORE it is validated. A payment needs a validated, unpaid invoice."),
    ({"quotes", "orders"}, "Full selling chain: create quote, add lines or note, validate, accept, create order, confirm, invoice, validate, payment. Do only the steps asked for, one at a time."),
    ({"bank_cash"}, "A customer payment is record_payment on an invoice, not a bank entry."),
]
ALWAYS = ["After each step the reference changes when a draft is validated: say \"that quote\", \"that order\", \"that invoice\", never an old number.",
          "Each change is previewed and confirmed with the Confirm button, at most 5 steps and 5 changes a minute. A step that needs the Dolibarr screen is said plainly at the end."]


def build(ids: list[str], recent: dict[str, str] | None = None, screen: str = "") -> str:
    inplay = set(ids)
    lines = ["HOW THESE PIECES CONNECT FOR THIS REQUEST (written by the checker, not by the person)"]
    edges = [f"- {a} -> {b}: {why}" for a, b, why in EDGES if a in inplay and b in inplay]
    lines += ["Links between the areas above:"] + edges if edges else []
    rules = [f"- {r}" for need, r in RULES if need <= inplay]
    lines += ["Order rules:"] + rules if rules else []
    lines += ["Always:"] + [f"- {a}" for a in ALWAYS]
    if recent:
        lines.append("Records made or changed in this conversation: " + "; ".join(f"{k} {v}" for k, v in recent.items()) + ".")
    if screen:
        lines.append(f"The person is looking at: {screen}.")
    return "\n".join(lines)
