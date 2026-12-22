INVOICES AND PAYMENTS (what customers owe and what they paid)

What it is
- An invoice is what a customer owes. It has lines, a total with tax, a status, and a balance (total minus payments). A credit note is a negative invoice (credit notes are not available through this assistant).
- A draft invoice has a temporary reference like (PROV180). Validating gives the final reference like IN2612-0177 and fixes it. Only a validated invoice can receive a payment.
- A payment is money received against an invoice: an amount, a date, a method (bank transfer, cash, cheque, card and so on) and the bank account it went into. Payments get PAY references.

Statuses and what comes next
- Draft -> validate_invoice -> Unpaid (validated) -> record_payment for the full amount -> Paid (closed). Part payment leaves it unpaid with a smaller balance. An invoice can also be abandoned (written off).
- An invoice made from an order (create_invoice_from_order) or directly (create_draft_invoice, from a customer and products or an accepted quote) is a DRAFT: validate it before recording a payment.
- mark_invoice sets a validated invoice to paid or unpaid WITHOUT recording any money. Use record_payment when money actually arrived.
- A validated invoice cannot be changed. set_to_draft sends it back to draft so lines can change (not possible once payments exist).

Where it is on screen
- Top menu "Billing | Payment": customer invoices (list and "New invoice"), supplier invoices, and payments. An invoice page shows the status, lines, payments received and the buttons Validate, Enter payment, Classify paid.
- open_screen can open: invoices (list), unpaid_invoices (the list filtered to unpaid), new_invoice (blank form).

What you can do here
- list_unpaid_invoices: amounts still owed, optionally for one customer or overdue only. get_invoice: one invoice's total, status and balance. get_customer_summary: what one company owes.
- create_invoice_from_order, create_draft_invoice, validate_invoice, record_payment (needs the invoice, the amount, the method and the bank account; the date is today unless said), mark_invoice, set_to_draft, create_pdf.
- add_line, change_line, remove_line, add_note_to_record: only on a draft invoice.
- delete_record (kind invoice): only a draft. Editing or deleting a payment is not possible through this assistant (Dolibarr's API does not expose payment ids); say that it is done on the invoice page.

Rules and traps
- The amount in a spoken payment can be misheard: read the preview figures before confirming. "A thousand rupees" is 1000.
- Check the amount in the preview against the invoice balance. If the person gives no bank account and there are several, ask which one; offer the account names as numbered choices.
- After validating, say "that invoice", never the old (PROV...) number.
- "Send the invoice" is create_pdf, which opens the send-email page; the person presses Send there.

Examples
- "Create the invoice for that order" -> create_invoice_from_order; "validate it" -> validate_invoice.
- "We received 1000 rupees by bank transfer against that invoice into the Operating Current Account" -> record_payment.
- "Show me the overdue bills" -> list_unpaid_invoices. "How much does Sharma owe?" -> get_customer_summary.
- "Mark invoice IN2612-0177 as paid" -> mark_invoice (no money recorded).

Links
- Invoices come from orders or accepted quotes; payments go into bank accounts (see bank_cash). Reports on receivables read the invoices (see reports).
