"""Tool definitions for product and stock look-ups."""

from ._base import PRODUCT, ep, obj, reads, s, tool

get_product_info = tool(
    "get_product_info",
    "Use to look up a product by name, reference or item number and read its price, unit and description. "
    "Do not use to check how many are in stock, use check_stock for that.",
    obj({"product": s("Product name, reference or item number as the person said it", "item 42")}, ["product"]),
    **reads(required_rights=["produit.lire"],
            dolibarr_endpoint=ep("GET", "/products/ref/{ref}"),
            supporting_endpoints=[ep("GET", "/products")],
            resolvers=[PRODUCT()],
            notes="Also the product lookup step of chains (the brief's find_product): no separate find_product tool is registered."),
)

check_stock = tool(
    "check_stock",
    "Use to find out how many units of a product are on hand, in total and per warehouse. "
    "Do not use to read price or description, use get_product_info for that.",
    obj({"product": s("Product name, reference or item number as the person said it", "item 42"),
         "warehouse": s("Only count this warehouse. Leave out for all warehouses", "Pune")}, ["product"]),
    **reads(required_rights=["produit.lire", "stock.lire"],
            dolibarr_endpoint=ep("GET", "/products/{id}/stock"),
            supporting_endpoints=[ep("GET", "/products"), ep("GET", "/warehouses")],
            resolvers=[PRODUCT()],
            notes="Dolibarr's getStock() checks produit.lire only; we also require stock.lire, which can only narrow access."),
)
TOOLS = [get_product_info, check_stock]
