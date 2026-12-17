# To-do (combined, 2026-12-18; to be continued)

Done before this list: sales flow, edit tools and guarded deletes, record search, audit log and viewer, safety tests, typed demo script, voice test (9 of 14 lines right first time).

## Panel inside Dolibarr
1. Voice panel as a Dolibarr module (new files under `htdocs/custom/voice`, no Dolibarr source edits), demo instance first.
2. A much better screen: large preview card, clear listening state, tool steps shown as they run.
3. After a confirmed change, open that record's Dolibarr page.

## Hearing and speaking
4. Local speech-to-text from Hugging Face (Whisper), given customer and product names and ERP words as hints.
5. Better text-to-speech.
6. Match heard names to real records (spelling and sound-alike); ask "did you mean ...?" before creating a new one.
7. "That quote", "that order" instead of reading codes.

## Correctness
8. Enforce business rules in code, e.g. no order from a quote that is not validated or accepted (needs your decision).
9. Log every tool call in order; compare with the expected sequence and flag wrong ones.
10. A repeatable audio test set (several voices, accents, noise): word errors and task success per change.

## Further engineering
11. Correct a preview by voice ("make it 4") without starting again.
12. One sign-in: use the Dolibarr login for the panel.
13. Measure and cut reply time; stream speech and replies.
14. One command that starts database, web server, panel and speech models, with a health check.
15. Check every write by reading the record back, and report mismatches.
16. Review the limit of five changes a minute.

## Gaps against the Dolibarr screen
17. Invoice without an order, including from a quote, with line changes.
18. Create the PDF of a quote, order or invoice (`PUT /documents/builddoc`; not yet tried). The API has no call to email it.
19. Adjust stock (`POST /stockmovements`).
20. Reopen or edit a quote or order (back to draft, delivery date, payment terms).

All the other screen-only actions, to be added as well (every change gets a preview and a click to confirm):
- Quotes and orders: mark as billed, assign contacts.
- Invoices: mark paid or unpaid, apply a discount or credit note.
- Payments: edit or delete.
- Bank: add or edit an account, transfer, add, change or delete an entry.
- Stock: add or edit warehouses.
- Products: delete, edit other details, supplier purchase prices, variants and kits.
- Customers: delete, merge, bank details, sales representative, price level, discounts.
- Emailing a PDF: no API call for it, so it needs another route (to be decided).

## Decision: confirm by click, no code for now
23. Every change is confirmed by clicking Confirm on the preview. A spoken yes never confirms; a spoken no still cancels. Drop the typed code everywhere. Security to be revisited later.

## Model-only actions (nothing changes in Dolibarr)
21. Summaries and reports ("how did sales go this month", "summarise this customer"): code fetches the records and computes every figure, the model only writes the wording, in a call with no tools so record text cannot trigger a change. Today the model's own wording is not shown after a lookup.
22. Treat such requests as their own kind: no preview or confirmation, still role-checked and logged.

## DeepSeek prompt and context
24. Try several prompt drafts and compare them on the same test requests.
25. Candidates to add: active customer and product names; worked tool sequences; the record last discussed; common mishearings; status rules as hard facts. Cut the removed modules from the index.
26. Check how much of item 25 a better voice model solves by itself, so it is not also built into the prompt.

## On request only
- A short guide to finding things in Dolibarr (not to be written until asked).
