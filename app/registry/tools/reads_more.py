"""Further read-only tools: lists and look-ups beyond the basic ones."""

from ._base import CUSTOMER, PRODUCT, SUPPLIER, ep, n, obj, reads, s, tool

LIVE = "Call shape verified by tests/live_reads against the throwaway instance."

list_contacts = tool(
    "list_contacts",
    "Use to read the people who work at one customer or supplier, with their phone numbers. "
    "Do not use for company details or balances.",
    obj({"customer_name": s("Company whose contact people are wanted", "Acme Traders")}, ["customer_name"]),
    **reads(required_rights=["societe.contact.lire"], dolibarr_endpoint=ep("GET", "/contacts"),
            supporting_endpoints=[ep("GET", "/thirdparties")], resolvers=[CUSTOMER()],
            notes="GET /contacts?thirdparty_ids=<socid>. " + LIVE),
)

get_invoice = tool(
    "get_invoice",
    "Use to read a single invoice by its number: lines, total, amount paid and due date. "
    "Do not use to find who owes money, use list_unpaid_invoices.",
    obj({"invoice_reference": s("Invoice number as printed", "FA2606-0007")}, ["invoice_reference"]),
    **reads(required_rights=["facture.lire"], dolibarr_endpoint=ep("GET", "/invoices/{id}"),
            supporting_endpoints=[ep("GET", "/invoices")],
            notes="Number to id: GET /invoices sqlfilters (t.ref:=:'...'). " + LIVE),
)

list_quotes = tool(
    "list_quotes",
    "Use to see price offers already made, for one customer or all. "
    "Do not use to make a new offer or to look at orders.",
    obj({"customer_name": s("Only this customer's quotes. Leave out for all", "Acme Traders")}),
    **reads(required_rights=["propal.lire"], dolibarr_endpoint=ep("GET", "/proposals"),
            supporting_endpoints=[ep("GET", "/thirdparties")], resolvers=[CUSTOMER()],
            notes="GET /proposals?thirdparty_ids=<socid>, newest first. " + LIVE),
)

list_stock_movements = tool(
    "list_stock_movements",
    "Use to see recent goods received or issued for one product. "
    "Do not use for the quantity on hand now, use check_stock.",
    obj({"product": s("Product name, reference or item number", "flap disc"),
         "limit": n("How many recent movements", 5, "integer", minimum=1, maximum=20)}, ["product"]),
    **reads(required_rights=["stock.lire"], dolibarr_endpoint=ep("GET", "/stockmovements"),
            supporting_endpoints=[ep("GET", "/products/ref/{ref}"), ep("GET", "/products")], resolvers=[PRODUCT()],
            notes="sqlfilters (t.fk_product:=:<id>), sortfield t.rowid DESC. " + LIVE),
)

list_supplier_orders = tool(
    "list_supplier_orders",
    "Use to check purchases we placed with suppliers and whether they have arrived. "
    "Do not use for orders from customers.",
    obj({"supplier_name": s("Only this supplier. Leave out for all", "Ganga Pipes")}),
    **reads(required_rights=["fournisseur.commande.lire"], dolibarr_endpoint=ep("GET", "/supplierorders"),
            supporting_endpoints=[ep("GET", "/thirdparties")], resolvers=[SUPPLIER()],
            notes="GET /supplierorders?thirdparty_ids=<socid>. " + LIVE),
)

list_projects = tool(
    "list_projects",
    "Use to list projects or service jobs, for one customer or all. "
    "Do not use for the to-do items inside a project, use list_tasks.",
    obj({"customer_name": s("Only this customer's projects. Leave out for all", "Acme Traders")}),
    **reads(required_rights=["projet.lire"], dolibarr_endpoint=ep("GET", "/projects"),
            supporting_endpoints=[ep("GET", "/thirdparties")], resolvers=[CUSTOMER()],
            notes="GET /projects?thirdparty_ids=<socid>. " + LIVE),
)

list_tasks = tool(
    "list_tasks",
    "Use to list work tasks and their progress, optionally inside one project. "
    "Do not use for calendar events, use todays_agenda.",
    obj({"project_reference": s("Project reference. Leave out for all tasks", "PJ2606-0001")}),
    **reads(required_rights=["projet.lire"], dolibarr_endpoint=ep("GET", "/tasks"),
            supporting_endpoints=[ep("GET", "/projects")],
            notes="Project reference to id: GET /projects sqlfilters (t.ref:=:'...'); then /tasks sqlfilters (t.fk_projet:=:<id>). " + LIVE),
)

TOOLS = [list_contacts, get_invoice, list_quotes, list_stock_movements, list_supplier_orders, list_projects, list_tasks]
