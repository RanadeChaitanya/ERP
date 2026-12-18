# To-do (combined, 2026-12-18; status as of the end of the first execution)

Status key: DONE, PART (partly done), NOT (not started), HOLD (on hold at your request).

Done before this list: sales flow, edit tools and guarded deletes, record search, audit log and viewer, safety tests, typed demo script, voice test (9 of 14 lines right first time).

## Panel inside Dolibarr
1. [DONE] Voice panel as a Dolibarr module (new files under `htdocs/custom/voice`, no Dolibarr source edits), demo instance first.
2. [DONE] A much better screen: large preview card, clear listening state, tool steps shown as they run.
3. [DONE] After a confirmed change, open that record's Dolibarr page.

## Hearing and speaking
4. [DONE] Local speech-to-text from Hugging Face (Whisper), given customer and product names and ERP words as hints.
5. [DONE (Piper; judged by timing, not by ear)] Better text-to-speech.
6. [PART (a similar-customer warning when creating a customer; no 'did you mean' for products or the other records)] Match heard names to real records (spelling and sound-alike); ask "did you mean ...?" before creating a new one.
7. [DONE] "That quote", "that order" instead of reading codes.

## Correctness
8. [DONE (order only from an accepted quote)] Enforce business rules in code, e.g. no order from a quote that is not validated or accepted (needs your decision).
9. [DONE] Log every tool call in order; compare with the expected sequence and flag wrong ones.
10. [PART (stt_eval.py: 10 lines, 3 voices; no accents)] A repeatable audio test set (several voices, accents, noise): word errors and task success per change.

## Further engineering
11. [HOLD] Correct a preview by voice ("make it 4") without starting again.
12. [HOLD] One sign-in: use the Dolibarr login for the panel.
13. [HOLD] Measure and cut reply time; stream speech and replies.
14. [HOLD] One command that starts database, web server, panel and speech models, with a health check.
15. [HOLD] Check every write by reading the record back, and report mismatches.
16. [HOLD] Review the limit of five changes a minute.

## Gaps against the Dolibarr screen
17. [DONE] Invoice without an order, including from a quote, with line changes.
18. [DONE (PDF; open the email page)] Create the PDF of a quote, order or invoice (`PUT /documents/builddoc`; not yet tried). The API has no call to email it.
19. [DONE] Adjust stock (`POST /stockmovements`).
20. [DONE (reopen, back to draft, delivery date; payment terms NOT)] Reopen or edit a quote or order (back to draft, delivery date, payment terms).

All the other screen-only actions. **NOT built, except where marked** (every change gets a preview and a click to confirm):
- Quotes and orders: mark as billed, assign contacts.
- Invoices: mark paid or unpaid (DONE), apply a discount or credit note (NOT).
- Payments: edit or delete.
- Bank: add or edit an account, transfer, add, change or delete an entry.
- Stock: add or edit warehouses.
- Products: delete, edit other details, supplier purchase prices, variants and kits.
- Customers: delete, merge, bank details, sales representative, price level, discounts.
- Emailing a PDF: no API call for it, so it needs another route (to be decided).

## Decision: confirm by click, no code for now
23. [DONE] Every change is confirmed by clicking Confirm on the preview. A spoken yes never confirms; a spoken no still cancels. Drop the typed code everywhere. Security to be revisited later.

## Model-only actions (nothing changes in Dolibarr)
21. [DONE (write_report)] Summaries and reports ("how did sales go this month", "summarise this customer"): code fetches the records and computes every figure, the model only writes the wording, in a call with no tools so record text cannot trigger a change. Today the model's own wording is not shown after a lookup.
22. [DONE] Treat such requests as their own kind: no preview or confirmation, still role-checked and logged.

## DeepSeek prompt and context
24. [PART (A 51/52, B 52/52 measured, B is the default; C, D, E blocked by model credit, see docs/prompt_drafts.md)] Try several prompt drafts and compare them on the same test requests.
25. [PART (names list built, off)] Candidates to add: active customer and product names; worked tool sequences; the record last discussed; common mishearings; status rules as hard facts. Cut the removed modules from the index.
26. [PART (measured speech only; the prompt side is blocked by the model balance)] Check how much of item 25 a better voice model solves by itself, so it is not also built into the prompt.

## On request only
- A short guide to finding things in Dolibarr (not to be written until asked).


## Leftover screen-only actions (built 2026-12-18)
[DONE] create/rename warehouse, create bank account, transfer between accounts, add/remove bank entry, make me sales rep, customer discount credit, merge customers, mark order billed, add contact to order, rename product/description, delete unused customer or product. All click-confirm, live-tested on dolibarr_test.
[NOT POSSIBLE] edit/delete a payment (Dolibarr's API hides the payment id and has no delete), emailing a PDF itself (create_pdf opens Dolibarr's send page).
[NOT BUILT] credit notes, price levels (Dolibarr API error 500), purchase prices (API rejects), variants/kits, customer bank details.

## Cleanup before pushing to the repo (queued 2026-12-18)
[DONE except repo push] Delete unnecessary files, shorten and compact code, remove dead code, keep a tidy folder structure, write a proper README. Then ask for the repo link, push, and beep when done.

[DONE 2026-12-18] Real-model checks: drafts A-E measured (A,B,D 52/52; C,E 51/52), typed demo 14/14, voice demo 14/14. B stays the default.

## Second pass (2026-12-18)
[DONE] Smaller request: only the tools of the areas the request is about are sent (load_section adds an area; unclear requests or a bare customer name get all tools); example values dropped from the copy sent. About half the tokens on typical requests (estimate).
[DONE] Correct a preview by voice or typing: a phrase of 3+ unclear words ("make it 4") becomes a new request that sees the waiting preview and replaces it. One word or noise still cancels.
[DONE] Read-back check on the 12 new tools (the older ones already had it): a change Dolibarr did not save is reported, not called done.
[DONE] One command to start everything: scripts/start_all.ps1.
[NOT DONE] One sign-in with Dolibarr (needs a token bridge between the Dolibarr module and the panel: a security design, left for you to decide). Streaming the reply while it is written. A decision on the 5-changes-a-minute limit (WRITES_PER_MINUTE in .env).

## Third pass: latency, long messages, navigation (2026-12-18)
[DONE] Latency measured: Whisper small with beam 5 took 20 s for a 14 s sentence (3.8 s for a 4 s one); beam 1 takes about 3 s for both. Now STT_BEAM_SIZE=1, STT_THREADS=6, and both speech models are loaded at start (STT_WARMUP=true) so the first request is not slow. Spoken replies are cut to the first sentences (the screen shows all of it). The model is quick (0.4-0.9 s) when its prompt start repeats; a follow-up step now keeps the first request's tools so it hits the provider's cache.
[DONE] Long messages: the 15 s listening timeout also ended the wait while Whisper was still working, so any long sentence failed. The wait after the recording now has its own 120 s limit, a pause up to 1.5 s no longer ends the recording, and the longest message is 60 s. Test added.
[DONE] Multi-step requests: the follow-up step no longer adds steps nobody asked for (it used to propose validating an invoice nobody mentioned) and says "that quote" instead of a number that changes on validation.
[DONE] Navigation: new tool open_screen (16 Dolibarr screens: lists, stock, bank, agenda, new-record forms) plus a short "where things are" map in the guide. The Dolibarr module only accepts these exact pages.
[NOT DONE] One sign-in, streaming replies, the 5-changes-a-minute limit, credit notes/variants/kits/customer bank details (unchanged).
