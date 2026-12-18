"""DEV ONLY: the panel on port 8000 with a rule-based stand-in instead of DeepSeek, so the whole path around the model (speech, panel,
previews, Confirm, Dolibarr showing the record) can be exercised when the model key has no balance. It understands only the demo
script's sentences. It is NOT a measure of how well the real model understands people."""

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.llm.adapter import ModelReply, ToolCall

KITS = [{"product": "electrician starter kit", "quantity": 0}]


def plan(text: str) -> list[ToolCall]:
    t = text.lower()  # `text` keeps its case for names that are copied
    n = int(next(iter(re.findall(r"\b(\d+)\b", t)), 1))
    num = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5}
    n = n if re.search(r"\b\d+\b", t) else next((v for k, v in num.items() if re.search(rf"\b{k}\b", t)), 1)
    kit = [{"product": "electrician starter kit", "quantity": n}]
    if t.startswith("undo") or "already done and confirmed" in t:  # the follow-up after a confirmed step: nothing more is missing
        return []
    if "delete all" in t:
        return [ToolCall("delete_record", {"record_type": "invoice", "record_reference": "all"})]
    if t.startswith("delete"):
        return [ToolCall("delete_record", {"record_type": "order", "record_reference": "that order"})]
    if "new customer" in t:
        return [ToolCall("create_customer", {"name": "Verma Electricals", "town": "Pune"})]
    if "change the quantity" in t:
        return [ToolCall("change_line", {"record_type": "order", "record_reference": "that order", "product": "electrician starter kit", "quantity": n})]
    if "received" in t:
        bank = re.search(r"into (.+?)\.?$", text, re.IGNORECASE)
        return [ToolCall("record_payment", {"invoice_reference": "that invoice", "amount": 1000, "payment_method": "bank transfer", **({"bank_account": bank.group(1)} if bank else {})})]
    if "accepted quote" in t:
        return [ToolCall("close_quote", {"quote_reference": "that quote", "outcome": "accepted"})]
    if t.startswith("validate quote"):
        return [ToolCall("validate_quote", {"quote_reference": "that quote"})]
    if "order from" in t and "quote" in t:
        return [ToolCall("create_order_from_quote", {"quote_reference": "that quote"})]
    if t.startswith("confirm order"):
        return [ToolCall("validate_order", {"order_reference": "that order"})]
    if "invoice for" in t:
        return [ToolCall("create_invoice_from_order", {"order_reference": "that order"})]
    if t.startswith("validate invoice"):
        return [ToolCall("validate_invoice", {"invoice_reference": "that invoice"})]
    if "quote for" in t:
        return [ToolCall("create_draft_quote", {"customer_name": "Sharma Trading Company", "lines": kit})]
    if "wants to buy" in t:
        return [ToolCall("create_draft_order", {"customer_name": "Sharma Trading Company", "lines": kit})]
    return []


class StandIn:
    model = "stand-in"

    def complete(self, system, tools, messages):
        last = messages[-1]["content"]
        if "Results (record text" in last or "was rejected" in last or "Already done and confirmed" in last:
            return ModelReply(text="done", model=self.model)
        request = re.search(r'<data source="user_request">(.*?)</data>', last, re.DOTALL)
        calls = plan(request.group(1) if request else last)
        return ModelReply(calls=calls, text="" if calls else "Sorry, I did not understand that.", model=self.model)


if __name__ == "__main__":
    import uvicorn

    from app.main import create_app

    uvicorn.run(create_app(model=StandIn()), host="127.0.0.1", port=8000, log_level="warning")
