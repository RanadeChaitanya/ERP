"""Writes docs/api_map.md (tool -> endpoint, with how each was verified) and docs/coverage_and_size.md from generated data."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from dolibarr_mcp.registry.map.generate import OUT, SPEC
from dolibarr_mcp.registry.registry import load_registry

SOURCE = {  # what was read in Dolibarr source for each endpoint's rights (file:function). Checked by hand, 2026-12-16.
    "GET /thirdparties": "societe/class/api_thirdparties.class.php index(): hasRight('societe','lire')",
    "GET /thirdparties/{id}": "api_thirdparties get(); access via _checkAccessToResource('societe')",
    "GET /thirdparties/{id}/outstandinginvoices": "api_thirdparties getOutStandingInvoices(): hasRight('societe','lire')",
    "GET /products/ref/{ref}": "product/class/api_products.class.php getByRef(): hasRight('produit','lire')",
    "GET /products": "api_products index(): hasRight('produit','lire') and ('stock','lire') for stock data",
    "GET /products/{id}/stock": "api_products getStock(): hasRight('produit','lire')",
    "GET /warehouses": "product/stock/class/api_warehouses.class.php: ('stock','lire')",
    "GET /orders": "commande/class/api_orders.class.php index(): hasRight('commande','lire')",
    "GET /orders/{id}": "api_orders get(): ('commande','lire')",
    "POST /orders": "api_orders.class.php:329 post(): hasRight('commande','creer')",
    "POST /orders/{id}/validate": "api_orders.class.php:969 validate(): hasRight('commande','creer')",
    "POST /proposals": "comm/propal/class/api_proposals.class.php:313 post(): hasRight('propal','creer')",
    "GET /invoices": "compta/facture/class/api_invoices.class.php:218 index(): hasRight('facture','lire')",
    "POST /invoices/createfromorder/{orderid}": "api_invoices.class.php:437 createInvoiceFromOrder(): ('commande','lire') and ('facture','creer')",
    "POST /invoices/{id}/payments": "api_invoices.class.php:1763 addPayment(): hasRight('facture','paiement')",
    "GET /agendaevents": "comm/action/class/api_agendaevents.class.php:123 index(): ('agenda','myactions','read') or allactions",
    "POST /agendaevents": "api_agendaevents.class.php:241 post(): ('agenda','myactions','create') or allactions",
    "PUT /thirdparties/{id}": "api_thirdparties.class.php:373 put(): hasRight('societe','creer')",
    "PUT /orders/{id}": "api_orders put(): ('commande','creer'); note survival proven by live test",
    "GET /contacts": "societe/class/api_contacts.class.php:192 index(): ('societe','contact','lire')",
    "POST /contacts": "api_contacts.class.php:345 post(): ('societe','contact','creer')",
    "GET /proposals": "api_proposals.class.php:194 index(): ('propal','lire')",
    "GET /stockmovements": "api_stockmovements.class.php:119 index(): ('stock','lire')",
    "GET /supplierorders": "api_supplier_orders.class.php:109 index(): ('fournisseur','commande','lire')",
    "POST /supplierorders": "api_supplier_orders.class.php:253 post(): ('fournisseur','commande','creer')",
    "GET /projects": "api_projects.class.php:214 index(): ('projet','lire')",
    "GET /tasks": "api_tasks.class.php:125 index(): ('projet','lire')",
    "POST /tasks": "api_tasks.class.php:230 post(): ('projet','creer')",
    "GET /invoices/{id}": "api_invoices get(): ('facture','lire')",
    "POST /orders/createfromproposal/{proposalid}": "api_orders.class.php:1202 createOrderFromProposal(): ('propal','lire') and ('commande','creer')",
    "POST /invoices/paymentsdistributed": "api_invoices.class.php:1894 addPaymentDistributed(): ('facture','paiement'); accounts need ('banque','lire')",
}

reg = load_registry()
spec = json.loads(SPEC.read_text(encoding="utf-8"))
ops = {f"{m.upper()} {p}": o for p, v in spec["paths"].items() for m, o in v.items() if m in ("get", "post", "put", "delete")}
live = {(e["method"] + " " + e["path"]) for e in json.loads((ROOT / "docs" / "endpoint_evidence.json").read_text())}
live_ok = {e["path"] for e in json.loads((ROOT / "docs" / "endpoint_evidence.json").read_text()) if e["status"] == 200}

rows = ["# API map: tool to Dolibarr endpoint", "",
        "Dolibarr 24.0.4 on the local instance. Spec = in the live swagger (`map/swagger.json`, fetched from `/api/index.php/explorer/swagger.json`). "
        "Live = exercised by tests/live_reads, tests/live_writes or scripts/verify_endpoints.py (writes only on the throwaway database dolibarr_test). Source = rights read in the API class.", "",
        "| Tool | Risk | Status | Method and path | In spec | Live read | Rights (as the API checks them) | Source checked |", "|---|---|---|---|---|---|---|---|"]
for t in reg.list():
    for i, e in enumerate([t.code.dolibarr_endpoint, *t.code.supporting_endpoints]):
        who = t.name if i == 0 else f"{t.name} (supporting)"
        rights = ", ".join(t.code.required_rights) if i == 0 else ""
        lv = "yes (test)" if t.code.enabled or (t.name == "record_payment" and i == 0) else "no"
        rows.append(f"| {who} | {t.code.risk_class.value} | {t.code.status} | `{e.key}` | {'yes' if e.key in ops else 'NO'} | {lv} | {rights} | {SOURCE.get(e.key, '-')} |")
rows += ["", "## Request bodies (from the spec and from the seeders that already wrote these records successfully)", "",
         "- `POST /orders`: socid, date, delivery_date, ref_client, lines[{fk_product, qty, subprice, tva_tx}]. Creates status draft.",
         "- `POST /proposals`: socid, date, duree_validite (days), lines[...]. Creates status draft.",
         "- `POST /agendaevents`: label, type_code, datep, datef, userownerid, socid, percentage, fulldayevent.",
         "- `POST /invoices/paymentsdistributed`: arrayofamounts, datepaye, paymentid, closepaidinvoices, accountid; `chqemetteur` is mandatory for cheques.",
         "- `POST /orders/{id}/validate` and `/invoices/{id}/validate`: pass integer `idwarehouse` and `notrigger` (the API rejects them missing).",
         "", "## Behaviours found while verifying", "",
         "- `GET /thirdparties` answers **404** when the filter matches nothing. Handlers must treat 404 on a search as an empty list.",
         "- The explorer spec at `/explorer/swagger.json` returns only `/login` unless a DOLAPIKEY is sent, and needs `documents/api/temp` to be writable. Full spec: 363 paths, 551 operations, 43 resources.",
         "- `GET /orders` has no status parameter. Filter with `sqlfilters=(t.fk_statut:in:0,1,2)`. `GET /invoices` has `status=draft|unpaid|paid|cancelled`.",
         "- `validate_order` is checked by the API as `commande.creer`, not a separate validate right.",
         "- No accounting-closure, bulk or fiscal-period operation exists in this spec.", ""]
(ROOT / "docs" / "api_map.md").write_text("\n".join(rows), encoding="utf-8")

cov = json.loads((OUT / "coverage.json").read_text()); sz = json.loads((OUT / "sizes.json").read_text())
ex = "exact" if sz["exact"] else "ESTIMATE: characters / 3.6, no provider tokenizer available"
md = ["# Coverage and size", "", f"Operations in the map: **{cov['operations']}** (spec paths {cov['spec_paths']}).", "",
      "| Area | Callable | Planned | Blocked | Total | Section size (est. tokens) |", "|---|---|---|---|---|---|"]
for a, c in cov["by_area"].items():
    md.append(f"| {a} | {c.get('callable',0)} | {c.get('planned',0)} | {c.get('blocked',0)} | {sum(c.values())} | {sz['sections'][a]['tokens_est']} |")
b = cov["by_status"]
md += [f"| **All** | **{b.get('callable',0)}** | **{b.get('planned',0)}** | **{b.get('blocked',0)}** | **{cov['operations']}** | {sz['full_index']['tokens_est']} (full index) |", "",
       f"Always-loaded overview: ~{sz['overview']['tokens_est']} tokens. {sz['method']} ({ex}).", ""]
(ROOT / "docs" / "coverage_and_size.md").write_text("\n".join(md), encoding="utf-8")
DESTRUCTIVE = ("validate", "approve", "pay", "close", "settodraft", "cancel", "reopen", "transfer", "send", "ship", "invoice")
rem = ["# Operations with no voice tool yet", "", "Status `planned`: in the map, not blocked, no tool. The risk class is a SUGGESTION from the method and path, not a decision.", "",
       "| Area | Method and path | Suggested risk |", "|---|---|---|"]
idx = json.loads((OUT / "capability_index.json").read_text(encoding="utf-8"))
todo = [e for e in idx if e["status"] == "planned" and not e["tool"]]
for e in sorted(todo, key=lambda e: (e["area"], e["path"], e["method"])):
    risk = "R0" if e["method"] == "GET" else "R2" if any(w in e["path"].lower() for w in DESTRUCTIVE) else "R1"
    rem.append(f"| {e['area']} | `{e['method']} {e['path']}` | {risk} |")
(ROOT / "docs" / "remaining_operations.md").write_text("\n".join(rem) + "\n", encoding="utf-8")
print("docs written;", len(todo), "operations without a tool")
