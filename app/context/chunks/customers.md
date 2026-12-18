CUSTOMERS, PROSPECTS AND CONTACTS (Dolibarr "Third parties")

What it is
- A third party is any company or person we deal with: a customer, a prospect, a supplier, or several at once. The same record is used everywhere (quotes, orders, invoices, payments all point to it).
- A contact is a person who works at a third party (name, phone, email, job). A third party can have many contacts. Contacts are also what an order uses to say who to bill, who to ship to and who the customer's own contact is.
- A customer has a town and address, a sales representative (the Dolibarr user who looks after it), payment terms, and optional discounts (a fixed amount credit that is taken off the next invoice).

Where it is on screen
- Top menu "Third parties". Lists: all third parties, prospects, customers, suppliers. The "New third party" and "New contact" buttons are on those lists. A third party page has tabs: the card itself, Contacts/Addresses, the proposals, orders and invoices of this customer, Notes, Documents and the agenda (events) of this customer.
- open_screen can open: customers (the list), new_customer (the blank form).

What you can do by voice
- find_customer: part of a name gives matching companies with their town (one line each). With no name it lists the newest. Use it when the name is unclear or two companies sound alike, and let the person pick by number.
- get_customer_summary: one company, its details and what it owes. Use for "tell me about", "how much does X owe".
- create_customer: needs the company name; town, phone and email are optional. update_customer: the customer plus the new phone, email, town or address.
- list_contacts (optional customer), create_contact (needs the company and the person's surname; first name, phone, email optional), update_contact (the person plus the new phone or email).
- set_sales_rep: makes the speaker the customer's sales representative.
- add_customer_discount: a fixed credit before tax; the tax rate is fixed at 18 percent in this build.
- merge_customers: keeps one customer and deletes the duplicate after moving its records. It cannot be undone, so it is always previewed and read back.
- assign_contact: puts a contact on an order with a role: customer, billing or shipping.
- delete_record (kind customer or contact): a customer can be deleted only if nothing was ever recorded for it; otherwise it must be done on screen.

Rules and traps
- Names come from speech. "Sharma Trading Company" can arrive as "Sharma Traders" or a similar company. When two companies match, ask which one; offer the matching names as numbered choices. Never guess between two.
- A town said with a name ("Sharma in Nashik") picks between companies with the same name.
- Creating a customer that already exists is refused or asked about: check with find_customer when the person says "new customer" for a name that sounds familiar.
- The person can only see and change what their Dolibarr rights allow; if Dolibarr refuses, say so plainly and point to the screen.

Examples
- "Who is Sharma Trading?" -> get_customer_summary (or find_customer if several match).
- "Add a new customer Verma Electricals in Pune" -> create_customer with the town.
- "Save Meera Kulkarni, phone 9800000001, as a contact at Sharma Trading Company" -> create_contact.
- "Make me the sales rep for Sharma" -> set_sales_rep.
- "Merge the two Sharma companies" -> ask which one to keep, then merge_customers.

Links
- Customers are the start of selling: a quote, order or invoice always needs a customer first. What a customer owes comes from the invoices and payments area. Visits and calls with a customer are in the agenda area.
