"""Trains the tiny chunk classifier: potion-base-8M static embeddings (3.5 ms per request on this CPU) + one logistic regression per chunk.
Training text is generated from templates (below); the 49 hand-labelled requests in tests/context/labels.py are NEVER trained on, only used to score.
Usage: python scripts/train_chunk_classifier.py   -> writes app/context/model/chunks.npz"""
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
from model2vec import StaticModel
from sklearn.linear_model import LogisticRegression

from app.context import select

CUST = ["Sharma Trading Company", "Verma Electricals", "Acme Traders", "Patil Hardware", "Kulkarni Stores", "Mehta Enterprises", "Desai Tools", "Nair Supplies", "Rao Industries", "Joshi Traders"]
PROD = ["electrician starter kit", "safety helmet", "copper wire", "cable drum", "item 42", "work gloves", "steel bracket", "LED panel", "power drill", "extension board"]
REF = ["PR2612-0022", "SO2612-0177", "IN2612-0177", "PROV111", "SO2611-0042", "IN2610-0009", "PR2611-0031"]
ACC = ["Petty Cash", "the Operating Current Account", "the savings account", "the main bank account"]
T = {
 "customers": ["Find the customer {C}", "Tell me about {C}", "Add a new customer called {C} in Pune", "Who is {C}?", "Save {N} as a contact at {C}", "Update the phone number of {C} to 98{D}", "Make me the sales rep for {C}", "Show me the contacts of {C}", "Give {C} a discount of 500 rupees", "Create a customer {C}", "Look up {C}", "Change the email of {C}"],
 "products_stock": ["How many {P} do we have in stock?", "What is the price of the {P}?", "Add {Q} units of {P} to stock", "Change the price of {P} to {D}", "Create a product called {P} at {D} rupees with 18 percent tax", "Show stock movements for the {P}", "Is there enough {P} for {Q} pieces?", "Create a new warehouse called North", "Remove {Q} {P} from stock", "Rename the {P}"],
 "quotes": ["Give {C} a quote for {Q} {P}", "Create a quote for {C}", "Validate quote {R}", "{C} accepted quote {R}", "{C} declined the quote", "Send quote {R} back to draft", "List the quotes we sent out", "Make me an estimate for {Q} {P} for {C}", "Close the quote as signed", "Price offer for {C}, {Q} {P}", "Add a note to the quote saying valid for 30 days"],
 "orders": ["{C} wants to buy {Q} {P}", "Make an order for {C} for {Q} {P}", "Confirm order {R}", "Which orders are still pending?", "Change the quantity of the {P} on that order to {Q}", "Put a note on order {R} saying deliver after Monday", "Make an order from quote {R}", "Set the delivery date of order {R} to next Friday", "{C} needs {Q} {P}", "Mark the order as delivered", "Show me order {R}", "Reopen order {R}"],
 "invoices_payments": ["Create the invoice for order {R}", "Validate invoice {R}", "We received {D} rupees by bank transfer against invoice {R}", "Show me the overdue bills", "How much does {C} owe us?", "Mark invoice {R} as paid", "Bill {C} for {Q} {P}", "Record a payment of {D} rupees for {R}", "List the unpaid invoices", "Invoice the customer for that order", "Customer paid {D} in cash against {R}"],
 "bank_cash": ["Transfer {D} rupees from {A} to {A2}", "Create a bank account called {N}", "Add a bank fee of {Q}50 rupees to {A}", "Remove the bank fee entry from {A}", "Move {D} from {A} to {A2}", "What is in {A}?", "Add interest of {D} rupees to {A}", "Put {D} rupees into {A}"],
 "agenda_tasks": ["What is on my calendar today?", "Book a visit to {C} on 12 January at 11", "Book a meeting with {C} next Tuesday at 3 pm", "Move the visit to Friday at 10", "Cancel the {C} meeting", "Add a task to the project: call the supplier", "What do I have tomorrow?", "Schedule a call with {C} on Monday morning", "Remind me to follow up with {C}", "Show my agenda for next week"],
 "documents_pdf": ["Make a PDF of quote {R}", "Print the invoice {R}", "Email order {R} to the customer", "Send the quote to {C}", "Generate a PDF for {R}", "Email the invoice to {C}", "I need a printout of {R}"],
 "corrections_undo": ["Undo that", "Delete order {R}", "Delete invoice {R}", "Cancel that order", "Reopen order {R}", "Merge the two {C} companies", "Remove the last line from the quote", "Send order {R} back to draft", "That was wrong, undo it", "Remove the contact {N}", "Delete the draft quote"],
 "reports": ["Write me a short summary of {C}", "Give me a sales report for this month", "Who are our top five customers by orders?", "Which customers owe us the most this month?", "How many orders did we get this month?", "What does a draft order mean?", "How does a quote turn into money?", "Explain what validating an invoice does", "Total sales this week", "Which products sell the most?", "Orders above {D} rupees this month", "Summarise our receivables"],
 "navigation": ["Open the bank accounts", "Take me to the unpaid invoices", "Where do I find payments?", "Show me the stock screen", "Go to the new quote form", "Open the agenda", "Where do I see stock movements?", "Take me to the customers list", "Open the home page", "Where is the new invoice page?"],
 "purchasing_screen_only": ["Order {Q}00 {P} from our supplier", "Ship order {R}", "Pay our supplier {D} rupees from the bank", "Make a credit note for invoice {R}", "Receive the goods from the supplier", "Show me our supplier orders", "Approve the purchase order", "Mark the shipment as delivered", "Create a supplier invoice"],
}
JOIN = [" and then ", ", and after that ", ", then ", " and "]


def fill(t: str, rng: random.Random) -> str:
    a = rng.sample(ACC, 2)
    return t.format(C=rng.choice(CUST), P=rng.choice(PROD), R=rng.choice(REF), Q=rng.randint(2, 9), D=rng.randint(2, 99) * 100, N=rng.choice(["Meera Kulkarni", "Ravi Shah", "Savings", "Nikhil Rao"]), A=a[0], A2=a[1])


def data(n_multi: int = 900, seed: int = 7):
    rng = random.Random(seed); X, Y = [], []
    ids = select.ORDER
    for cid, ts in T.items():
        for t in ts:
            for _ in range(5):
                X.append(fill(t, rng)); Y.append({cid})
    for _ in range(n_multi):  # multi-step requests: two or three pieces joined, labels are the union
        cs = rng.sample(ids, rng.choice([2, 2, 3]))
        parts = [fill(rng.choice(T[c]), rng) for c in cs]
        text = parts[0]
        for p in parts[1:]:
            text += rng.choice(JOIN) + p[0].lower() + p[1:]
        X.append(text); Y.append(set(cs))
    return X, Y


def main() -> None:
    from tests.context.labels import LABELED
    m = StaticModel.from_pretrained("minishlab/potion-base-8M")
    X, Y = data(); E = m.encode(X)
    W, B = [], []
    for c in select.ORDER:
        y = np.array([c in s for s in Y])
        clf = LogisticRegression(C=8.0, max_iter=2000, class_weight="balanced").fit(E, y)
        W.append(clf.coef_[0]); B.append(clf.intercept_[0])
    W, B = np.array(W), np.array(B)
    out = ROOT / "app" / "context" / "model" / "chunks.npz"
    np.savez_compressed(out, W=W.astype(np.float32), B=B.astype(np.float32), ids=np.array(select.ORDER))
    print(f"trained on {len(X)} generated requests -> {out} ({out.stat().st_size//1024} KB)")
    P = 1 / (1 + np.exp(-(m.encode([t for t, _ in LABELED]) @ W.T + B)))
    for thr in (0.2, 0.3, 0.4, 0.5, 0.6):
        need = found = sent = 0
        for (text, want), p in zip(LABELED, P):
            got = set(select.with_links({select.ORDER[i] for i in np.where(p >= thr)[0]})) if (p >= thr).any() else set(select.ORDER)
            need += len(want); found += len(want & got); sent += len(got)
        print(f"threshold {thr}: found {found}/{need} ({100*found/need:.0f}%), avg chunks sent {sent/len(LABELED):.1f}")


main()
