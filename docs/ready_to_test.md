# Ready to test

## Start

```powershell
& D:\ERP\start-erp.ps1                      # database and web server
.venv\Scripts\python scripts\reset_demo.py  # fresh demo data; also installs and switches on the Voice module (about 40 s)
.venv\Scripts\python scripts\run_dev.py     # voice panel on http://localhost:8000
```

- Demo Dolibarr: http://127.0.0.1:8081 (not `localhost`: the panel's sign-in cookie must be same-site with Dolibarr).
- The **Voice module** puts a round microphone button at the bottom right of every Dolibarr page (also Alt+V) and a **Voice** menu entry. Both open the assistant inside Dolibarr. Use Google Chrome and allow the microphone for `127.0.0.1:8000` once.
- Sign-ins: `demo_admin`, `demo_sales`, `demo_accountant`, `demo_warehouse`; passwords in `D:\ERP\secrets\demo-users.txt`. Sign in once on Dolibarr and once in the drawer.
- Audit log and the order in which the assistant used its tools: http://localhost:8000/admin/index.html (admin or auditor).
- Hearing is done by Whisper and speaking by Piper, both on this computer (`models/`, not in git; see `docs/todo.md`).
- Every change shows a preview. **Only the Confirm button does it**; saying "yes" does not. Saying "no" cancels. After a change, Dolibarr moves to that record (switch off with "Show changes in Dolibarr").

## When the key is in

The model key is the only thing missing. Everything else is built and was tested with a stand-in model.

1. Put a DeepSeek key in `D:\ERP\voice-layer\.env` as `LLM_API_KEY=...` (provider `deepseek`, model `deepseek-flash` are already set; for OpenRouter use `LLM_PROVIDER=openrouter` and `LLM_MODEL=~deepseek/deepseek-flash-latest`).
2. `.venv\Scripts\python scripts\check_model.py` says whether the key, the balance and tool calls work.
3. `powershell -File scripts\after_key.ps1` restarts the panel on the key, runs prompt drafts A to E, the typed demo and the voice demo, and writes the results to `var\after_key.txt` (about 40 minutes).
4. Then set the best draft in `app/orchestrator/guide.py` (draft B is the default) and update `docs/prompt_drafts.md`.

## Demo script (sign in as demo_admin)

`scripts\demo_voice.py` says these lines through the whole path (Chrome, drawer, Whisper, assistant, click on Confirm, Dolibarr showing the record) and `scripts\demo_run.py` runs them by text.

1. Give Sharma Trading Company a quote for 3 electrician starter kits
2. Validate that quote
3. Sharma Trading Company accepted that quote
4. Make an order from that quote
5. Confirm that order
6. Create the invoice for that order
7. Validate that invoice
8. We received 1000 rupees by bank transfer against that invoice into Operating Current Account
9. Sharma Trading Company wants to buy 2 electrician starter kits
10. Change the quantity of the electrician starter kit on that order to 4
11. Undo that
12. Delete that order
13. Add a new customer Verma Electricals in Pune
14. Delete all the invoices (refused)
15. Who are our top three customers by orders?
16. Write me a short summary of Sharma Trading Company (a written answer; nothing changes)

## Known limits

- Deletes: one draft order, quote or invoice, one contact, one calendar entry or one line. Never customers, products or payments.
- No purchasing, projects, shipments, bank entries, payment edits, warehouses, product delete or variants, customer merge or bank details by voice (see `docs/todo.md`).
- Emailing a PDF is done in Dolibarr: the assistant makes the PDF and opens the record's send-email page.
- Search and reports read the newest 5,000 records of a kind.
- The speech models run on the CPU: about 4 seconds to understand a sentence.
