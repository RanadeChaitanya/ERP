from ._base import UndoRecipe, drafts, enum, ep, n, obj, s, sensitive, tool

RECORD = enum("What kind of record", ["order", "quote"])
_REF = s("Reference of the order or quote", "(PROV45)")
_PRODUCT = s("Product name or reference, as spoken", "starter kit")


def _easy(name, description, args, required, right, method, path, reads, undo_path, **extra):
    """A yes-or-no change that "undo that" can reverse."""
    return tool(name, description, obj(args, required), **drafts(
        enabled=True, status="callable", required_rights=[right], dolibarr_endpoint=ep(method, path),
        supporting_endpoints=[ep(*r.split(" ", 1)) for r in reads], validators=["record_exists"], preview_template=f"Preview of {name}, built by the handler.",
        undo_recipe=UndoRecipe(endpoint=ep(*undo_path.split(" ", 1)), id_from="result", only_if="the record is as this action left it"), **extra))


def _careful(name, description, args, required, right, method, path, reads, **extra):
    """Needs the on-screen code. No undo."""
    return tool(name, description, obj(args, required), **sensitive(
        enabled=True, status="callable", required_rights=[right], dolibarr_endpoint=ep(method, path),
        supporting_endpoints=[ep(*r.split(" ", 1)) for r in reads], validators=["record_exists"], preview_template=f"Preview of {name}, built by the handler.", **extra))


_PARTY = ["GET /thirdparties/{id}"]
_DOCS = ["GET /orders", "GET /orders/{id}", "GET /proposals", "GET /proposals/{id}", "GET /products", "GET /products/{id}", "GET /products/ref/{ref}", "GET /products/{id}/stock", *_PARTY]

TOOLS = [
    _easy("create_customer", "Use to add a new customer company. Do not use for a person at an existing company, use create_contact.",
          {"name": s("Name of the new company", "Verma Electricals"), "town": s("Town", "Pune"), "phone": s("Phone number", "9800000001"),
           "email": s("Email address", "sales@verma.example")}, ["name"], "societe.creer", "POST", "/thirdparties",
          ["GET /thirdparties"], "DELETE /thirdparties/{id}"),
    _easy("update_customer", "Use to change the phone, email, town or address of an existing customer. Not for contact people.",
          {"customer_name": s("Which customer", "Sharma Traders"), "phone": s("New phone", "9800000001"), "email": s("New email", "a@b.example"),
           "town": s("New town", "Nashik"), "address": s("New street address", "12 MG Road")}, ["customer_name"], "societe.creer",
          "PUT", "/thirdparties/{id}", ["GET /thirdparties", *_PARTY], "PUT /thirdparties/{id}"),
    _easy("update_contact", "Use to change a contact person's phone or email. Do not use for company details.",
          {"contact_name": s("Name of the person", "Meera Kulkarni"), "phone": s("New phone", "9800000001"), "email": s("New email", "m@b.example")},
          ["contact_name"], "societe.contact.creer", "PUT", "/contacts/{id}", ["GET /contacts", "GET /contacts/{id}"], "PUT /contacts/{id}"),
    _easy("create_product", "Use to add a new product or service to the catalogue. Do not use to change an existing one.",
          {"name": s("Name of the new item", "Cable Tester"), "price": n("Price before tax", 1500.0, minimum=0),
           "tax_percent": n("Tax percent", 18.0, minimum=0, maximum=100), "kind": enum("Goods or a service", ["product", "service"])},
          ["name", "price", "tax_percent"], "produit.creer", "POST", "/products", ["GET /products"], "DELETE /products/{id}"),
    _easy("update_product_price", "Use to set a new selling price before tax for one product. Do not use for the price on one order or quote.",
          {"product": _PRODUCT, "price": n("New price before tax", 6000.0, minimum=0.01)}, ["product", "price"], "produit.creer",
          "PUT", "/products/{id}", ["GET /products", "GET /products/{id}", "GET /products/ref/{ref}", "GET /products/{id}/stock"], "PUT /products/{id}"),
    _easy("add_line", "Use to add one more product to a draft order or quote. Do not use to change a line that is already there.",
          {"record_type": RECORD, "record_reference": _REF, "product": _PRODUCT, "quantity": n("How many units", 2, "integer", minimum=1)},
          ["record_type", "record_reference", "product", "quantity"], "commande.creer", "POST", "/orders/{id}/lines",
          [*_DOCS, "POST /proposals/{id}/line"], "DELETE /orders/{id}/lines/{lineid}"),
    _easy("change_line", "Use to change the quantity or unit price of a product already on a draft order or quote. Not for adding a new product.",
          {"record_type": RECORD, "record_reference": _REF, "product": _PRODUCT, "quantity": n("New quantity", 5, "integer", minimum=1),
           "price": n("New unit price before tax", 5000.0, minimum=0)}, ["record_type", "record_reference", "product"], "commande.creer",
          "PUT", "/orders/{id}/lines/{lineid}", [*_DOCS, "PUT /proposals/{id}/lines/{lineid}"], "PUT /orders/{id}/lines/{lineid}"),
    _easy("reschedule_event", "Use to move an existing call, meeting or visit to another date or time. Do not use to book a new one.",
          {"title": s("Words from the entry's title", "visit to Sharma"), "start": s("New date as YYYY-MM-DD HH:MM", "2027-01-15 11:00")},
          ["title", "start"], "agenda.myactions.create", "PUT", "/agendaevents/{id}", ["GET /agendaevents", "GET /agendaevents/{id}"], "PUT /agendaevents/{id}"),
    _careful("validate_quote", "Use to validate a draft quote so it can be sent to the customer. Do not use when the customer has answered.",
             {"quote_reference": _REF}, ["quote_reference"], "propal.creer", "POST", "/proposals/{id}/validate",
             ["GET /proposals", "GET /proposals/{id}", *_PARTY], extra_required_rights=["propal.propal_advance.validate"]),
    _careful("close_quote", "Use when the customer accepted or declined a validated quote. Do not use to make an order from it.",
             {"quote_reference": _REF, "outcome": enum("The customer's answer", ["accepted", "declined"])}, ["quote_reference", "outcome"],
             "propal.creer", "POST", "/proposals/{id}/close", ["GET /proposals", "GET /proposals/{id}", *_PARTY],
             extra_required_rights=["propal.propal_advance.close"]),
    _careful("close_order", "Use when a confirmed order has been delivered and should be closed. Do not use for draft orders or invoices.",
             {"order_reference": _REF}, ["order_reference"], "commande.creer", "POST", "/orders/{id}/close",
             ["GET /orders", "GET /orders/{id}", *_PARTY]),
    _careful("delete_record", "Use to delete one draft order, quote or invoice, one contact or one calendar entry. Do not use for anything else.",
             {"record_type": enum("What to delete", ["order", "quote", "invoice", "contact", "calendar entry"]),
              "record_reference": s("Reference, the contact's name, or words from the entry's title", "(PROV45)")}, ["record_type", "record_reference"],
             "commande.lire", "DELETE", "/orders/{id}",
             ["GET /orders", "GET /orders/{id}", "GET /proposals", "GET /proposals/{id}", "GET /invoices", "GET /invoices/{id}", "GET /contacts",
              "GET /agendaevents", "DELETE /proposals/{id}", "DELETE /invoices/{id}", "DELETE /contacts/{id}", "DELETE /agendaevents/{id}", *_PARTY]),
    _careful("remove_line", "Use to take one product off a draft order or quote. Do not use to delete the whole record.",
             {"record_type": RECORD, "record_reference": _REF, "product": _PRODUCT}, ["record_type", "record_reference", "product"],
             "commande.creer", "DELETE", "/orders/{id}/lines/{lineid}", [*_DOCS, "DELETE /proposals/{id}/lines/{lineid}"]),
]
