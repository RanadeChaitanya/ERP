"""Tool definitions for finding and summarising customers."""

from ._base import CUSTOMER, ep, n, obj, reads, s, tool

find_customer = tool(
    "find_customer",
    "Use to look up a customer by name or part of a name, or with no name to list the newest customers. "
    "Do not use to create a customer or to read their orders or invoices.",
    obj({"customer_name": s("Name or part of the name, as spoken. Leave out to list the newest", "Acme Traders"),
         "limit": n("How many to list", 10, "integer", minimum=1, maximum=50)}),
    **reads(required_rights=["societe.lire"],
            dolibarr_endpoint=ep("GET", "/thirdparties"),
            validators=[],
            notes="mode=1 (customers only), sqlfilters on nom/name_alias. Dolibarr answers 404 when nothing matches: the handler must turn that into an empty list."),
)

get_customer_summary = tool(
    "get_customer_summary",
    "Use to see one known customer's unpaid invoice total and number of open orders. "
    "Do not use to search for a customer by a partial name, use find_customer for that.",
    obj({"customer_name": s("Full name of the customer, as spoken", "Acme Traders")}, ["customer_name"]),
    **reads(required_rights=["societe.lire"],
            dolibarr_endpoint=ep("GET", "/thirdparties/{id}"),
            supporting_endpoints=[ep("GET", "/thirdparties"), ep("GET", "/thirdparties/{id}/outstandinginvoices"), ep("GET", "/orders")],
            resolvers=[CUSTOMER()]),
)
TOOLS = [find_customer, get_customer_summary]
