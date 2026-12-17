from ._base import CUSTOMER, enum, ep, n, obj, reads, s, tool

_READS = ["/orders", "/proposals", "/contacts", "/products", "/thirdparties", "/thirdparties/{id}"]

search_records = tool(
    "search_records",
    "Use for questions that filter, sort, count, total or rank records, like top customers this month or orders above an amount. "
    "Do not use for one named record or to change anything.",
    obj({"record_type": enum("What to look through", ["customers", "contacts", "products", "quotes", "orders", "invoices"]),
         "customer_name": s("Only this customer's records", "Acme Traders"),
         "status": enum("Only this status", ["draft", "open", "confirmed", "delivered", "accepted", "declined", "unpaid", "paid"]),
         "date_from": s("Earliest date, YYYY-MM-DD", "2026-12-01"),
         "date_to": s("Latest date, YYYY-MM-DD", "2026-12-31"),
         "min_amount": n("Only totals or prices of at least this", 10000.0, minimum=0),
         "text": s("Words the name, reference or town must contain", "Pune"),
         "sort_by": enum("Sort by", ["date", "total", "name"]),
         "order": enum("Which end comes first", ["highest or newest first", "lowest or oldest first"]),
         "group_by": enum("Add up the totals per customer", ["customer"]),
         "limit": n("How many to list", 5, "integer", minimum=1, maximum=50)}, ["record_type"]),
    **reads(required_rights=["societe.lire"], dolibarr_endpoint=ep("GET", "/invoices"),
            supporting_endpoints=[ep("GET", p) for p in _READS], resolvers=[CUSTOMER()],
            notes="One page of the newest 500 records, filtered in our code."),
)
TOOLS = [search_records]
