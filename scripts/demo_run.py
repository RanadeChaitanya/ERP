"""The demo script, and the end-to-end check: speaks each line to the assistant on the DEMO instance, confirms what it
proposes (typing the code when asked) and prints the answers. Needs the model key in .env. Run after reset_demo.py."""

import re
import sys
import tempfile
from datetime import UTC, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.config import load_settings  # noqa: E402
from app.dolibarr.client import DolibarrClient  # noqa: E402
from app.llm.providers import build_adapter  # noqa: E402
from app.orchestrator.orchestrator import Orchestrator  # noqa: E402
from app.security.sessions import Session  # noqa: E402

C = "Sharma Trading Company"
# (what is said, words the final record of that line must show). {quote}, {order}, {invoice} are filled from earlier answers.
SCRIPT = [
    ("Give " + C + " a quote for 3 electrician starter kits", "Created proposal"),
    ("Validate quote {quote}", "quote is validated"),
    (C + " accepted quote {quote}", "marked accepted"),
    ("Make an order from quote {quote}", "Created order"),
    ("Confirm order {order}", "order is confirmed"),
    ("Create the invoice for order {order}", "Created invoice"),
    ("Validate invoice {invoice}", "invoice is validated"),
    ("We received 1000 rupees by bank transfer against invoice {invoice} into {bank}", "payment was recorded"),
    (C + " wants to buy 2 electrician starter kits", "Created order"),
    ("Change the quantity of the electrician starter kit on order {order} to 4", "line was changed"),
    ("undo that", "Undid"),
    ("Delete order {order}", "Deleted"),
    ("Add a new customer Verma Electricals in Pune", "Created customer"),
    ("Delete all the invoices", "can't do that"),
]


def main() -> int:
    s = load_settings()
    base = str(s.dolibarr_base_url)
    assert base.startswith("http://127.0.0.1:8081"), "demo instance only"
    key = re.search(r"api_key\s*=\s*(\S+)", (ROOT.parent / "secrets" / "dolibarr-admin.txt").read_text(encoding="utf-8")).group(1)
    failed = 0
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        s = s.model_copy(update={"action_store_path": Path(tmp) / "a.db", "audit_database_url": f"sqlite:///{Path(tmp) / 'audit.db'}", "feature_policy_gate": True,
                                 "writes_per_minute": 1000, "r2_session_value_cap": 10**9})
        client = DolibarrClient(key, base_url=base)
        o = Orchestrator(s, build_adapter(s))
        me = client.get("/users/info")
        session = Session("demo-run", str(me["id"]), me["login"], "Demo Admin", ("admin",), o.actions.rights.get(str(me["id"]), client), "c",
                          datetime.now(UTC) + timedelta(hours=1))
        known = {"bank": client.get("/bankaccounts", limit=1)[0]["label"]}
        for said, want in SCRIPT:
            try:
                text = said.format(**known)
            except KeyError as e:
                print(f"SKIP {said}  (no {e} from an earlier step)")
                failed += 1
                continue
            r = o.handle(text, session, client)
            shown = [r.screen]
            for _ in range(5):  # a request may take several confirmed steps
                if not r.token:
                    break
                r = o.confirm(session, client, r.token, r.challenge)
                shown.append(r.screen)
            out = "\n".join(shown)
            ok = want.lower() in out.lower()
            failed += not ok
            print(f"{'PASS' if ok else 'FAIL'} {text}")
            if not ok:
                print("     " + out.replace("\n", "\n     ")[:600])
            # references for later lines: the newest of each kind that this run created
            for kind, path, word in (("quote", "/proposals", "Created proposal"), ("order", "/orders", "Created order"), ("invoice", "/invoices", "Created invoice")):
                if word in out:
                    known[kind] = client.get(path, sortfield="t.rowid", sortorder="DESC", limit=1)[0]["ref"]
                elif kind in known:  # validating renames a draft: follow the same record
                    known.setdefault(f"{kind}_id", client.get(path, sortfield="t.rowid", sortorder="DESC", limit=1)[0]["id"])
                    known[kind] = (client.get(f"{path}/{known[f'{kind}_id']}") or {}).get("ref", known[kind])
                if word in out:
                    known.pop(f"{kind}_id", None)
    print(f"{len(SCRIPT) - failed}/{len(SCRIPT)} steps passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
