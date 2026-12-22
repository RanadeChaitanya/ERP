"""Further tools that change something: purchasing drafts, contacts, tasks and stock."""

from ._base import CUSTOMER, PRODUCT, SUPPLIER, UndoRecipe, drafts, ep, lines_arg, obj, s, tool

create_contact = tool(
    "create_contact",
    "Use to save a new contact person at an existing company, with name and phone or email. "
    "Do not use to add a new company or change an existing person.",
    obj({"customer_name": s("Company the person works for", "Acme Traders"),
         "last_name": s("Surname, or the only name given", "Kulkarni"),
         "first_name": s("First name, if given", "Meera"),
         "phone": s("Phone number exactly as said", "9800000001"),
         "email": s("Email address, if given", "meera@example.com")}, ["customer_name", "last_name"]),
    **drafts(enabled=True, status="callable",
              required_rights=["societe.contact.creer"], dolibarr_endpoint=ep("POST", "/contacts"),
             supporting_endpoints=[ep("GET", "/thirdparties"), ep("GET", "/contacts")], resolvers=[CUSTOMER()],
             validators=["customer_active"],
             preview_template="Save contact {first_name} {last_name} at {customer_name}: phone {phone}, email {email}.",
             undo_recipe=UndoRecipe(endpoint=ep("DELETE", "/contacts/{id}"), id_from="result", only_if="contact was created by this assistant"),
             notes="Body: socid, lastname (mandatory), firstname, phone_pro, email."),
)

create_task = tool(
    "create_task",
    "Use to add a piece of work to an existing project. "
    "Do not use for a calendar appointment (use create_agenda_event).",
    obj({"project_reference": s("Project the task belongs to", "PJ2606-0001"),
         "title": s("What has to be done", "Install the new compressor"),
         "due_date": s("Finish by, YYYY-MM-DD", "2026-12-24")}, ["project_reference", "title"]),
    **drafts(enabled=True, status="callable",
              required_rights=["projet.creer"], dolibarr_endpoint=ep("POST", "/tasks"),
             supporting_endpoints=[ep("GET", "/projects/{id}"), ep("GET", "/projects"), ep("GET", "/tasks/{id}")], validators=["record_exists", "date_not_past"],
             preview_template="Add task '{title}' to project {project_reference}, due {due_date}.",
             undo_recipe=UndoRecipe(endpoint=ep("DELETE", "/tasks/{id}"), id_from="result", only_if="task was created by this assistant"),
             notes="API mandatory fields: ref, label, fk_project. The handler generates the ref."),
)

create_draft_supplier_order = tool(
    "create_draft_supplier_order",
    "Use to prepare a draft purchase from a supplier, to restock. "
    "Do not use when a customer is buying from us, use create_draft_order.",
    obj({"supplier_name": s("Supplier to buy from", "Ganga Pipes"), "lines": lines_arg("Products and quantities to buy")},
        ["supplier_name", "lines"]),
    **drafts(enabled=True, status="callable",
              required_rights=["fournisseur.commande.creer"], dolibarr_endpoint=ep("POST", "/supplierorders"),
             supporting_endpoints=[ep("GET", "/products/ref/{ref}"), ep("GET", "/products/{id}"), ep("GET", "/thirdparties"), ep("GET", "/products"), ep("GET", "/supplierorders/{id}")],
             resolvers=[SUPPLIER(), PRODUCT("lines[].product")], validators=["product_exists", "qty_positive"],
             preview_template="Create a DRAFT purchase order to {supplier_name}: {lines}.",
             undo_recipe=UndoRecipe(endpoint=ep("DELETE", "/supplierorders/{id}"), id_from="result", only_if="purchase order is still a draft"),
             notes="Body: socid, date, lines[{fk_product, qty, subprice, tva_tx}]."),
)

create_order_from_quote = tool(
    "create_order_from_quote",
    "Use when a customer accepts an existing quote: copies it into a draft order. "
    "Do not use when there is no quote yet, use create_draft_order.",
    obj({"quote_reference": s("Reference of the accepted quote", "PR2606-0009")}, ["quote_reference"]),
    **drafts(enabled=True, status="callable", required_rights=["propal.lire", "commande.creer"],
             dolibarr_endpoint=ep("POST", "/orders/createfromproposal/{proposalid}"),
             supporting_endpoints=[ep("GET", "/proposals"), ep("GET", "/proposals/{id}"), ep("GET", "/thirdparties/{id}")],
             validators=["record_exists"],
             preview_template="Create a DRAFT order from quote {quote_reference} for {customer_name}: total {total}.",
             undo_recipe=UndoRecipe(endpoint=ep("DELETE", "/orders/{id}"), id_from="result", only_if="order is still a draft"),
             notes="The API copies the quote whatever its status; we refuse a declined quote."),
)

TOOLS = [create_contact, create_task, create_draft_supplier_order, create_order_from_quote]
