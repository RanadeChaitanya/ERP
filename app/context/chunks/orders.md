SALES ORDERS (customer orders)

What it is
- A sales order is what a customer has agreed to buy: lines of products and quantities, a total, an optional delivery date, and contacts for the customer, billing and shipping.
- A draft order has a temporary reference like (PROV55). Confirming (validating) it gives its final reference like SO2612-0177 and fixes it. Making or confirming an order does not move stock; stock moves when the goods are shipped, which is done on the Dolibarr screen.

Statuses and what comes next
- Draft -> validate_order (Confirmed) -> shipment in progress -> Delivered (closed, close_order) . A confirmed order can be invoiced: create_invoice_from_order makes a DRAFT invoice. An order can be cancelled; a closed or cancelled order can be opened again with reopen_order; a confirmed order can go back to draft with set_to_draft so the lines can change.
- mark_order_billed marks a confirmed order as billed without making an invoice (for orders that were invoiced another way).
- Shipments and receptions are screen-only: if a request includes shipping an order, do the other steps and then say plainly that shipping must be done on the order page.

Where it is on screen
- Top menu "Commerce", then "Customer orders": the list and "New order". An order page shows the status, lines, the Validate / Create invoice / Classify buttons, and tabs for contacts, documents, notes and events.
- open_screen can open: orders (list), new_order (blank form).

What you can do by voice
- create_draft_order: needs a customer and products with quantities. "X wants to buy 2 kits" and "X needs 2 kits" mean exactly this: call it straight away without checking stock first.
- create_order_from_quote: from an accepted quote, same lines.
- add_line, change_line, remove_line, add_note_to_record, set_delivery_date: only on a draft (the delivery date can also be set on a confirmed order in some cases; if Dolibarr refuses, say so).
- validate_order, close_order (delivered), reopen_order, set_to_draft, assign_contact (role customer, billing or shipping), mark_order_billed.
- list_open_orders (optional customer) and get_order (one order's lines, total, status): reads only.
- delete_record (kind order): only a draft.

Rules and traps
- The reference changes on validation: after validating say "that order", never the old (PROV...) number.
- An order must be confirmed before an invoice can be made from it.
- "Make an order and confirm it" is two steps and needs two confirmations; each step is shown as a preview and confirmed with the Confirm button. The person never confirms by saying yes.
- Do not invent steps: if they asked only for an order, do not confirm or invoice it.

Examples
- "Sharma Trading Company wants to buy 2 electrician starter kits" -> create_draft_order.
- "Confirm that order" -> validate_order. "Bill the customer for it" -> create_invoice_from_order.
- "Change the quantity of the kit on that order to 4" -> change_line. "Put a note on the order: deliver after Monday" -> add_note_to_record.
- "Which orders are still pending?" -> list_open_orders.

Links
- An order starts from a customer (or an accepted quote), uses products, and leads to an invoice and a payment.
