"""Tool definitions for customer orders."""

from ._base import CUSTOMER, PRODUCT, UndoRecipe, drafts, ep, lines_arg, obj, reads, s, sensitive, tool

list_open_orders = tool(
    "list_open_orders",
    "Use to list customer orders that are not finished yet, for one customer or for everyone. "
    "Do not use to read the lines of one order, use get_order for that.",
    obj({"customer_name": s("Only this customer's orders. Leave out for all customers", "Acme Traders")}),
    **reads(required_rights=["commande.lire"],
            dolibarr_endpoint=ep("GET", "/orders"),
            resolvers=[CUSTOMER()],
            supporting_endpoints=[ep("GET", "/thirdparties")],
            notes="Open = draft, validated or shipment in progress: sqlfilters (t.fk_statut:in:0,1,2). Verified live: status 3 (delivered) is the only status with rows in the demo data, so this returns an empty list there."),
)

get_order = tool(
    "get_order",
    "Use to read one customer order: its customer, status, lines and totals. "
    "Do not use to list many orders, use list_open_orders for that.",
    obj({"order_reference": s("Order reference as printed on the document", "CO2606-0012")}, ["order_reference"]),
    **reads(required_rights=["commande.lire"],
            dolibarr_endpoint=ep("GET", "/orders/{id}"),
            supporting_endpoints=[ep("GET", "/orders")],
            notes="Reference to id: GET /orders with sqlfilters (t.ref:=:'...')."),
)

create_draft_order = tool(
    "create_draft_order",
    "Use when a customer is placing an order: saves a draft sales order with the delivery date. "
    "Do not use for a price offer (use create_draft_quote), or to confirm or change an existing order.",
    obj({"customer_name": s("Name of the customer, as spoken", "Acme Traders"),
         "lines": lines_arg("Products and quantities to order"),
         "delivery_date": s("Delivery date as YYYY-MM-DD. Work out words like Friday from today's date given in the prompt", "2026-12-18"),
         "customer_reference": s("The customer's own purchase order number, if they gave one", "PO/2026/4410")},
        ["customer_name", "lines"]),
    **drafts(enabled=True, status="callable",
              required_rights=["commande.creer"],
             dolibarr_endpoint=ep("POST", "/orders"),
             supporting_endpoints=[ep("GET", "/products/ref/{ref}"), ep("GET", "/products/{id}"), ep("GET", "/thirdparties/{id}"), ep("GET", "/thirdparties"), ep("GET", "/products"), ep("GET", "/products/{id}/stock")],
             resolvers=[CUSTOMER(), PRODUCT("lines[].product")],
             validators=["customer_active", "product_exists", "qty_positive", "stock_warning", "date_not_past"],
             preview_template="Create a DRAFT order for {customer_name} ({town}): {lines}. Delivery {delivery_date}.",
             undo_recipe=UndoRecipe(endpoint=ep("DELETE", "/orders/{id}"), id_from="result", only_if="order is still a draft"),
             notes="Body fields used by the working seeder: socid, date, delivery_date, ref_client, lines[{fk_product, qty, subprice, tva_tx}]. Undo calls DELETE, which is a blocked operation for the model: it runs only from our undo handler on drafts we created."),
)

validate_order = tool(
    "validate_order",
    "Use to confirm a draft customer order so it becomes a firm order. "
    "Do not use to create an order or to invoice it.",
    obj({"order_reference": s("Reference of the draft order to confirm", "CO2606-0012")}, ["order_reference"]),
    **sensitive(enabled=True, status="callable",
              required_rights=["commande.creer"],
                extra_required_rights=["commande.order_advance.validate"],
                value_cap_key="validate_order",
                dolibarr_endpoint=ep("POST", "/orders/{id}/validate"),
                supporting_endpoints=[ep("GET", "/orders"), ep("GET", "/orders/{id}"), ep("GET", "/thirdparties/{id}")],
                validators=["record_exists", "order_is_draft"],
                preview_template="CONFIRM order {order_reference} for {customer_name}: total {total}. This fixes the order and may reserve stock.",
                notes="API validate() checks commande.creer only (api_orders.class.php:969). The screen (commande/card.php:160) checks commande.order_advance.validate when MAIN_USE_ADVANCED_PERMS is on, else commande.creer. We require the stricter right either way (narrowing). Body needs integer idwarehouse and notrigger. Evidence: docs/notes.md section 4.3."),
)
TOOLS = [list_open_orders, get_order, create_draft_order, validate_order]
