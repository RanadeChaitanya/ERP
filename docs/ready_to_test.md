# Ready to test

## Start

```powershell
& D:\ERP\start-erp.ps1                      # database and web server
.venv\Scripts\python scripts\reset_demo.py  # fresh demo data (about 40 s)
.venv\Scripts\python scripts\run_dev.py     # voice panel on http://localhost:8000
```

- Demo Dolibarr: http://127.0.0.1:8081 (the "Voice" menu opens the panel). Use Google Chrome for the microphone.
- Sign-ins: `demo_admin`, `demo_sales`, `demo_accountant`, `demo_warehouse`; passwords in `D:\ERP\secrets\demo-users.txt`.
- Audit log: http://localhost:8000/admin/index.html (admin or auditor, after signing in on the panel).

## Demo script (sign in as demo_admin)

Say each line, then answer the preview: "yes", or type the code and press Confirm for the sensitive ones.
`scripts\demo_run.py` runs the same lines by text and checks them.

1. Give Sharma Trading Company a quote for 3 electrician starter kits
2. Validate quote (the number just shown)
3. Sharma Trading Company accepted the quote
4. Make an order from the quote
5. Confirm the order
6. Create the invoice for the order
7. Validate the invoice
8. We received 1000 rupees by bank transfer against the invoice into Operating Current Account
9. Sharma Trading Company wants to buy 2 electrician starter kits
10. Change the quantity of the electrician starter kit on that order to 4
11. Undo that
12. Delete that order
13. Add a new customer Verma Electricals in Pune
14. Delete all the invoices (refused)
15. Who are our top three customers by orders?

## Known limits

- Deletes: one draft order, quote or invoice, one contact, one calendar entry or one line. Never customers, products or payments.
- No purchasing, projects, shipments or cancelling a confirmed order by voice (no tool, or the module is off).
- The record search reads the newest 500 records of a kind.
- The audit log shows edited or removed entries, but not entries cut off the end.
