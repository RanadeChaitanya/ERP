"""Tool definitions for quotes (Dolibarr calls them proposals)."""

from ._base import CUSTOMER, PRODUCT, UndoRecipe, drafts, ep, lines_arg, obj, s, tool

create_draft_quote = tool(
    "create_draft_quote",
    "Use when a customer asks what something would cost: prepares a draft price offer valid until a date. "
    "Do not use when the customer is already ordering (use create_draft_order).",
    obj({"customer_name": s("Name of the customer, as spoken", "Acme Traders"),
         "lines": lines_arg("Products and quantities to quote"),
         "valid_until": s("Last day the quote is valid as YYYY-MM-DD", "2027-01-15")},
        ["customer_name", "lines"]),
    **drafts(enabled=True, status="callable",
              required_rights=["propal.creer"],
             dolibarr_endpoint=ep("POST", "/proposals"),
             supporting_endpoints=[ep("GET", "/products/ref/{ref}"), ep("GET", "/products/{id}"), ep("GET", "/thirdparties"), ep("GET", "/products")],
             resolvers=[CUSTOMER(), PRODUCT("lines[].product")],
             validators=["customer_active", "product_exists", "qty_positive"],
             preview_template="Create a DRAFT quote for {customer_name} ({town}): {lines}. Valid until {valid_until}.",
             undo_recipe=UndoRecipe(endpoint=ep("DELETE", "/proposals/{id}"), id_from="result", only_if="quote is still a draft"),
             notes="Body fields used by the working seeder: socid, date, duration_validity, lines."),
)
TOOLS = [create_draft_quote]
