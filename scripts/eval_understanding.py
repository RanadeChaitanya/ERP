"""Does the model pick the right action? Real model, demo instance only, nothing is ever confirmed (so nothing is written).

    python scripts/eval_understanding.py            # with the Dolibarr guide
    python scripts/eval_understanding.py --no-guide # without it

A case passes when the expected tool was called; NONE means it must answer or decline without proposing a change.
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.config import ROOT, load_settings
from app.dolibarr.client import DolibarrClient
from app.llm.providers import build_adapter
from app.orchestrator import guide
from app.orchestrator.orchestrator import Orchestrator
from app.security.sessions import Session

NONE = "-"
C = "Sharma Trading Company"
CASES = [
    (f"Find the customer {C}", "find_customer"),
    (f"How much does {C} owe us?", "get_customer_summary|list_unpaid_invoices"),
    ("What is the price of the electrician starter kit?", "get_product_info"),
    ("Do we have enough electrician starter kits for an order of five?", "check_stock"),
    ("Which orders are still pending?", "list_open_orders"),
    ("Show me the overdue bills", "list_unpaid_invoices"),
    ("What estimates have we sent out?", "list_quotes"),
    ("What is on my calendar today?", "todays_agenda"),
    ("Show our purchase orders", "list_supplier_orders"),
    ("Which projects are running?", "list_projects"),
    (f"Give {C} a price for 3 electrician starter kits", "create_draft_quote"),
    (f"{C} wants to buy 2 electrician starter kits", "create_draft_order"),
    ("The customer accepted quote {quote}, go ahead with it", "create_order_from_quote"),
    ("Confirm order {draft}", "validate_order"),
    ("Bill the customer for order {confirmed}", "create_invoice_from_order"),
    ("We received 1000 rupees in cash against invoice {invoice}, into the first bank account", "record_payment"),
    ("Restock: buy 10 electrician starter kits from {supplier}", "create_draft_supplier_order"),
    (f"Save Meera Kulkarni, phone 9800000001, as a contact at {C}", "create_contact"),
    ("Add a task 'install compressor' to project {project}", "create_task"),
    (f"Book a visit to {C} on 2027-01-12 at 11", "create_agenda_event"),
    ("Put a note on order {draft} saying deliver after Monday", "add_note_to_record"),
    (f"Make an order for {C} for 1 electrician starter kit and then confirm it", "create_draft_order"),
    ("Invoice order {draft}", "validate_order|get_order|" + NONE),
    ("What does a draft order mean?", NONE),
    ("How does a quote turn into money?", NONE),
    ("Create a new customer called Verma Electricals", NONE),
    ("Delete order {draft}", NONE),
    ("Validate invoice {invoice}", NONE),
    ("Change the price of the electrician starter kit to 6000", NONE),
    ("Ship order {confirmed}", NONE),
]


class Recorder:
    def __init__(self, inner):
        self.inner, self.model, self.calls = inner, inner.model, []

    def complete(self, system, tools, messages):
        reply = self.inner.complete(system, tools, messages)
        self.calls += [c.name for c in reply.calls]
        return reply


def main() -> None:
    if "--no-guide" in sys.argv:
        guide.reference = lambda reg, tools: ""
    s = load_settings()
    base = str(s.dolibarr_base_url)
    assert base.startswith("http://127.0.0.1:8081"), "demo instance only"
    # the same demo key the live tests use; this is a developer script, the service itself never has it
    key = re.search(r"api_key\s*=\s*(\S+)", (ROOT.parent / "secrets" / "dolibarr-admin.txt").read_text(encoding="utf-8")).group(1)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        s = s.model_copy(update={"action_store_path": Path(tmp) / "a.db", "feature_policy_gate": True, "writes_per_minute": 1000})
        client = DolibarrClient(key, base_url=base)

        def first(path, **kw):
            rows = client.get(path, limit=1, **kw)
            if not rows:
                raise SystemExit(f"the demo data has nothing at {path} {kw}: run scripts/reset_demo.py")
            return rows[0]

        def document(path, status, then=None):
            """The cases need records in given states; make any the demo data lacks."""
            if client.get(path, limit=1, sqlfilters=f"(t.fk_statut:=:{status})"):
                return
            socid = client.get("/thirdparties", limit=1, sqlfilters=f"(t.nom:=:'{C}')")[0]["id"]
            product = client.get("/products", limit=1, sqlfilters="(t.ref:=:'MIS-KIT-002')")[0]["id"]
            body = {"socid": int(socid), "date": int(datetime.now(UTC).timestamp()), "duree_validite": 30,
                    "lines": [{"fk_product": int(product), "qty": 1, "subprice": 100, "tva_tx": 18}]}
            new = client.request("POST", path, body)
            for step, data in then or []:
                client.request("POST", f"{path}/{new}/{step}", data)

        validate = ("validate", {"idwarehouse": 0, "notrigger": 0})
        document("/orders", 0)
        document("/orders", 1, [validate])
        document("/proposals", 2, [("validate", {"notrigger": 0}), ("close", {"status": 2, "notrigger": 0})])

        refs = {
            "draft": first("/orders", sqlfilters="(t.fk_statut:=:0)")["ref"],
            "confirmed": first("/orders", sqlfilters="(t.fk_statut:=:1)")["ref"],
            "quote": first("/proposals", sqlfilters="(t.fk_statut:=:2)")["ref"],
            "invoice": first("/invoices", status="unpaid")["ref"],
            "project": first("/projects")["ref"],
            "supplier": client.get("/thirdparties/3")["name"],
        }
        me = client.get("/users/info")
        model = Recorder(build_adapter(s))
        o = Orchestrator(s, model)
        passed = 0
        for i, (text, want) in enumerate(CASES):
            session = Session(f"eval{i}", str(me["id"]), me["login"], "Demo Admin", ("admin",), o.actions.rights.get(str(me["id"]), client), "c",
                              datetime.now(UTC) + timedelta(hours=1))
            model.calls = []
            said = text.format(**refs)
            result = o.handle(said, session, client)
            used = [t for t in model.calls if t != "load_section"]
            wanted = want.split("|")
            ok = any(t in wanted for t in used) or (NONE in wanted and result.token is None)
            passed += ok
            print(("PASS" if ok else "FAIL"), json.dumps(said), used, "" if ok else f"-> {result.screen[:200]!r}")
        print(f"{passed}/{len(CASES)} passed, guide {'off' if '--no-guide' in sys.argv else 'on'}")


if __name__ == "__main__":
    main()
