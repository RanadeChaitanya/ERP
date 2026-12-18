QUOTES (also called proposals, estimates or price offers)

What it is
- A quote is a price offer to a customer: a list of lines (product, quantity, price, tax), a total, and a validity date (30 days by default).
- A draft quote has a temporary reference like (PROV111). Validating it gives it its final reference like PR2612-0022 and fixes it: after that the lines and the note can no longer change. To change a validated quote it must be sent back to draft first (set_to_draft).

Statuses and what comes next
- Draft -> validate_quote -> Open (validated, waiting for the customer) -> close_quote with accepted (Signed) or declined (Not signed) -> a signed quote can become an order (create_order_from_quote) or be billed directly (create_draft_invoice from the quote). Billed is set when it has been invoiced. A quote can also be cancelled.
- A quote becomes an order only after the customer accepted it. Do not make an order from a quote that is still draft or open: validate and accept it first.
- The reference changes when a draft is validated. After validating, say "that quote" and never reuse the old (PROV...) number.

Where it is on screen
- Top menu "Commerce", then "Commercial proposals": the list and the "New proposal" form. A quote page shows the status, the lines, the buttons for the next step and the tabs for documents, notes and events.
- open_screen can open: quotes (list), new_quote (blank form).

What you can do by voice
- create_draft_quote: needs a customer and products with quantities; the price comes from the product unless given. Makes a draft only.
- add_line, change_line, remove_line: only on a draft. add_note_to_record: a private note, only on a draft; if the person wants a note, add it before validating.
- validate_quote, then close_quote (accepted or declined). Then create_order_from_quote.
- set_to_draft: sends a validated quote back to draft so it can change.
- create_pdf: makes the PDF and opens Dolibarr's send-email page; the person sends the email there.
- list_quotes: quotes with status, optionally for one customer. delete_record (kind quote): only a draft.

Rules and traps
- Order of steps in one request: lines and notes first, then validate, then accept, then order. If the person says "validate it and add a note", do the note first, because it cannot be done after.
- "Give X a price for 3 kits" is a quote. "X wants to buy 3 kits" is an order, not a quote.
- Declined quotes cannot become orders.

Examples
- "Give Sharma Trading Company a quote for three electrician starter kits" -> create_draft_quote.
- "Validate that quote" -> validate_quote. "Sharma accepted it" -> close_quote (accepted). "Make an order from it" -> create_order_from_quote.
- "Make a PDF of the quote" -> create_pdf. "What quotes have we sent out?" -> list_quotes.

Links
- A quote needs a customer and products. An accepted quote leads to an order, then an invoice, then a payment (see orders and invoices_payments).
