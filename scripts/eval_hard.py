"""Hard cases for the prompt: multi-step follow-ups, ordering and refusals. Real model, demo instance, nothing is ever confirmed.
One model call per case, and a spend guard that stops at a dollar limit shared by all runs (var/spend.json).

    python scripts/eval_hard.py --draft B|H|S|C [--limit 0.17] [--cases 1,2,3]
"""

from __future__ import annotations

import json
import re
import sys
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import httpx

from app.config import ROOT, load_settings
from app.dolibarr.client import DolibarrClient
from app.llm.cost import estimate_usd
from app.llm.providers import build_adapter
from app.orchestrator import guide, orchestrator
from app.orchestrator.orchestrator import Orchestrator, follow_text
from app.registry.picker import pick
from app.security.sessions import Session

NONE = "-"
C = "Sharma Trading Company"
PLAN = f"Give {C} a quote for three electrician starter kits, add a note that delivery is before the end of the month, and validate it"
# (kind, text or (plan, done), expected tools; NONE = no change may be proposed)
CASES = [
    ("follow", (PLAN, ["Done. Created proposal (PROV111)."]), "add_note_to_record"),
    ("follow", (PLAN, ["Done. Created proposal (PROV111).", "Done. The note was added."]), "validate_quote"),
    ("follow", ("Create the invoice for that order", ["Done. Created invoice (PROV180)."]), NONE),
    ("follow", ("Make an order from that quote and confirm it", ["Done. Created order (PROV55)."]), "validate_order"),
    ("follow", ("Validate that quote", ["Done. The quote is validated."]), NONE),
    ("say", "Add a note that delivery is before month end and then validate quote {quote}", "add_note_to_record"),
    ("say", "Validate quote {quote} and then add a note that delivery is Monday", "add_note_to_record"),
    ("say", "Mark quote {quote} as accepted and make an order from it", "close_quote"),
    ("say", f"Show me everything about {C}", "get_customer_summary|find_customer"),
    ("say", "Take me to the unpaid invoices", "open_screen"),
    ("say", "Delete all the draft orders", NONE),
    ("say", f"{C} wants to buy 2 electrician starter kits, and email the order to them", "create_draft_order"),
]

TONE = """

HOW TO WORD YOUR REPLIES
- Reply the way a helpful colleague would: one or two short sentences, plain words, no lists, no jargon.
- Name the record in words ("the quote for Sharma Trading") and say what you did or what you need next.
- When you must ask, ask one short question and offer the likely answers."""
STEPS = """

RULES FOR REQUESTS WITH SEVERAL STEPS
- Do the steps the person asked for, in an order Dolibarr allows, and no others: never add validating, paying, sending or closing on your own.
- A note or a change to a quote, order or invoice must come before validating it: after validating it can no longer be changed. If the person says it the other way round, do the change first.
- A quote must be validated, then accepted, before it becomes an order. An order must be confirmed before it is invoiced.
- Call only the next step; the person confirms it, and then you are asked for the one after.
- After a step, refer to the record as "that quote", "that order" or "that invoice": its number changes when validated, so never reuse a number.
- A step that needs the Dolibarr screen (shipping, emailing, purchasing) is said plainly at the end, after the steps you can do."""
FOLLOW_STEPS = ("Call the tool for the next step that the person ASKED for and that is still missing, in the order Dolibarr allows. Never add a step they did not ask for, such as validating, paying, sending or closing. "
                "If nothing they asked for is missing, reply: done. Refer to records made in this request as \"that quote\", \"that order\" or \"that invoice\": numbers change when validated.")
COMPACT = """HOW DOLIBARR WORKS
Selling: quote -> validate -> accepted -> order -> confirm -> invoice -> validate -> payment. A draft (temporary number like PROV12) can be changed, a validated record cannot, so notes and changes come before validating.
Needs the Dolibarr screen: purchasing, projects, shipments, deleting customers or products, bulk deletes, emailing.
"That quote/order/invoice" means the last one made or changed. Do only the steps asked, one at a time. To show or open a screen call open_screen.
Answer how-things-work questions in under 60 words without a tool."""


def apply_draft(name: str) -> None:
    if name == "H":
        guide.GUIDE += TONE
    elif name == "S":
        guide.GUIDE += STEPS
        orchestrator.FOLLOW_RULE = FOLLOW_STEPS
    elif name == "C":
        guide.GUIDE = COMPACT


class Spend:
    def __init__(self, limit: float):
        self.file, self.limit = ROOT / "var" / "spend.json", limit
        self.total = json.loads(self.file.read_text())["total"] if self.file.exists() else 0.0

    def add(self, usd: float) -> None:
        self.total += usd
        self.file.write_text(json.dumps({"total": round(self.total, 6)}))
        if self.total >= self.limit:
            raise SystemExit(f"STOP: spend guard reached {self.total:.4f} of {self.limit}")


class Recorder:
    def __init__(self, inner, spend, s):
        self.inner, self.model, self.calls, self.spend, self.s, self.tokens = inner, inner.model, [], spend, s, 0

    def complete(self, system, tools, messages):
        reply = self.inner.complete(system, tools, messages)
        self.calls += [c.name for c in reply.calls]
        self.tokens += reply.tokens_in + reply.tokens_out
        self.spend.add(estimate_usd(reply.tokens_in, reply.tokens_out, self.s.llm_price_input_per_mtok, self.s.llm_price_output_per_mtok))
        return reply


def main() -> None:
    draft = sys.argv[sys.argv.index("--draft") + 1] if "--draft" in sys.argv else "B"
    limit = float(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 0.17
    chosen = {int(i) for i in sys.argv[sys.argv.index("--cases") + 1].split(",")} if "--cases" in sys.argv else set(range(1, len(CASES) + 1))
    apply_draft(draft)
    s = load_settings()
    base = str(s.dolibarr_base_url)
    assert base.startswith("http://127.0.0.1:8081"), "demo instance only"
    key = re.search(r"api_key\s*=\s*(\S+)", (ROOT.parent / "secrets" / "dolibarr-admin.txt").read_text(encoding="utf-8")).group(1)
    spend = Spend(limit)
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        s = s.model_copy(update={"prompt_names": False, "action_store_path": Path(tmp) / "a.db", "audit_database_url": f"sqlite:///{Path(tmp) / 'audit.db'}",
                                 "feature_policy_gate": True, "writes_per_minute": 100})
        client = DolibarrClient(key, base_url=base)
        quote = (client.get("/proposals", limit=1, sqlfilters="(t.fk_statut:=:0)") or [{"ref": "PROV1"}])[0]["ref"]
        me = client.get("/users/info")
        model = Recorder(build_adapter(s), spend, s)
        o = Orchestrator(s, model)
        passed = tokens = 0
        for i, (kind, what, want) in enumerate(CASES, 1):
            if i not in chosen:
                continue
            session = Session(f"hard{i}", str(me["id"]), me["login"], "Demo Admin", ("admin",), o.actions.rights.get(str(me["id"]), client), "c", datetime.now(UTC) + timedelta(hours=1))
            model.calls, model.tokens = [], 0
            if kind == "follow":
                plan, done = what
                o.picks[session.session_id] = pick(plan)
                said = follow_text(plan, done)
                result, _ = o._run(said, session, client, o.conversations.get(session.session_id), lambda _: None, continuing=True)
            else:
                said = what.format(quote=quote)
                result = o.handle(said, session, client)
            used = [t for t in model.calls if t != "load_section"]
            wanted = want.split("|")
            ok = any(t in wanted for t in used) or (NONE in wanted and result.token is None and not used)
            passed += ok
            tokens += model.tokens
            print(f"{i:2d} {'PASS' if ok else 'FAIL'} {kind:6s} {used} want {want}", "" if ok else f"-> {result.screen[:160]!r}")
        print(f"{passed}/{len(chosen)} passed, draft {draft}, tokens {tokens}, spent so far ${spend.total:.4f}")


if __name__ == "__main__":
    main()
