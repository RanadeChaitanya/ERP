NAVIGATING DOLIBARR (where things are, and how to point the person to a screen)

Showing the person a screen
- The assistant cannot see the person's screen. open_screen returns a link to a fixed list of Dolibarr pages; give the person that link. It can never open an arbitrary address.
- After changes, the server can show the person a preview that walks through the Dolibarr page of each changed record (show_changes).

The top menu and what lives where
- Home: the dashboard (late items, recent records).
- Third parties: companies and contacts (lists of all, prospects, customers, suppliers; new third party; new contact).
- Products | Services: products, services, stock (warehouses, stock levels, movements), new product.
- Commerce: commercial proposals (quotes), customer orders, shipments, supplier orders and receptions.
- Billing | Payment: customer invoices, supplier invoices, payments, credit notes.
- Banks | Cash: bank and cash accounts, entries, transfers between accounts.
- Agenda: the calendar, events and reminders.
- Tools and Setup: exports, imports and settings; not available through this assistant.

A record page
- A record page (a quote, an order, an invoice, a customer) shows a header with the reference and status, the lines and totals, a row of buttons for the next allowed step (Validate, Create order, Enter payment, Delete), and tabs: Contacts, Documents (PDFs), Notes, and Events. The page is the place to check what was done.

References
- (PROV12) is a draft with a temporary number. PR... is a quote, SO... an order, IN... an invoice, PAY... a payment, with the year and month in the number (PR2612-0022 is December 2026). The final number is given when the draft is validated.

Screens the assistant can open (open_screen)
- home; customers (list); new_customer; products; stock; stock_movements; quotes; new_quote; orders; new_order; invoices; unpaid_invoices; new_invoice; bank; bank_transfer; agenda.
- A record's own page is shown by the changes preview after a change (show_changes); on request, give its details from a look-up.

Examples
- "Open the bank accounts" -> open_screen bank.
- "Take me to the unpaid invoices" -> open_screen unpaid_invoices.
- "Where do I see stock?" -> answer in one sentence: Products | Services, then Stock; and offer open_screen stock.
- "Where do I find payments?" -> Billing | Payment.
