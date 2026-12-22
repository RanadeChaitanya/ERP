"""Tool definitions for the office side: bank, warehouses, customer data, merging and product details."""
from ._base import enum, n, s
from .sales import _PARTY, _REF, _careful

_ACC = s("Bank account name as spoken", "Petty Cash")
_WH = s("Warehouse name as spoken", "Pune Main")
_PRODUCT = s("Product name or reference, as spoken", "starter kit")
_ACCOUNTS = ["GET /bankaccounts", "GET /bankaccounts/{id}", "GET /bankaccounts/{id}/lines"]
_WHS = ["GET /warehouses", "GET /warehouses/{id}"]

TOOLS = [
    _careful("create_warehouse", "Use to add a new warehouse. Do not use to move or count stock (use adjust_stock).", {"name": s("Name of the new warehouse", "Nagpur Depot")}, ["name"],
             "stock.creer", "POST", "/warehouses", _WHS),
    _careful("update_warehouse", "Use to rename a warehouse or change its description. Do not use for stock quantities.",
             {"warehouse": _WH, "new_name": s("New name", "Pune Central"), "description": s("New description", "main store")}, ["warehouse"], "stock.creer", "PUT", "/warehouses/{id}", _WHS),
    _careful("create_bank_account", "Use to add a new bank account. Do not use to move money.", {"name": s("Name of the new account", "Savings Account")}, ["name"],
             "banque.configurer", "POST", "/bankaccounts", _ACCOUNTS),
    _careful("transfer_between_accounts", "Use to move money from one of our bank accounts to another. Do not use for a customer's payment (use record_payment).",
             {"from_account": _ACC, "to_account": _ACC, "amount": n("Amount to move", 5000.0, minimum=0.01), "description": s("Why, a few words", "cash deposit"),
              "date": s("Date as YYYY-MM-DD, if not today", "2027-01-15")}, ["from_account", "to_account", "amount"], "banque.transfer", "POST", "/bankaccounts/transfer", _ACCOUNTS),
    _careful("add_bank_entry", "Use to add one entry (money in or out) to a bank account, such as a fee. Do not use for a customer's payment of an invoice.",
             {"account": _ACC, "amount": n("Positive for money in, negative for money out", -250.0), "label": s("What it was", "bank fee"), "date": s("Date as YYYY-MM-DD, if not today", "2027-01-15")},
             ["account", "amount", "label"], "banque.modifier", "POST", "/bankaccounts/{id}/lines", _ACCOUNTS),
    _careful("remove_bank_entry", "Use to delete one bank entry that is not yet reconciled. Do not use to undo a customer's payment.",
             {"account": _ACC, "label": s("Words from the entry's label", "bank fee")}, ["account", "label"], "banque.modifier", "DELETE", "/bankaccounts/{id}/lines/{line_id}", _ACCOUNTS),
    _careful("set_sales_rep", "Use to make the person speaking the sales representative of a customer. Not for assigning someone else.",
             {"customer_name": s("Which customer", "Sharma Traders")}, ["customer_name"], "societe.creer", "POST", "/thirdparties/{id}/representative/{representative_id}", ["GET /thirdparties", "GET /thirdparties/{id}/representatives"]),
    _careful("add_customer_discount", "Use to give a customer a fixed discount credit for a later invoice. Do not use to change a price on an order.",
             {"customer_name": s("Which customer", "Sharma Traders"), "amount": n("Discount before tax", 500.0, minimum=0.01), "reason": s("Why, a few words", "goodwill")},
             ["customer_name", "amount"], "societe.creer", "POST", "/thirdparties/{id}/fixedamountdiscounts", ["GET /thirdparties", "GET /thirdparties/{id}/fixedamountdiscounts", *_PARTY]),
    _careful("merge_customers", "Use to merge a duplicate customer into the one to keep: the duplicate's records move over and it is deleted. Not for two different companies.",
             {"keep": s("The customer to keep", "Sharma Trading Company"), "merge_into_it": s("The duplicate that disappears", "Sharma Traders")}, ["keep", "merge_into_it"],
             "societe.creer", "PUT", "/thirdparties/{id}/merge/{idtodelete}", ["GET /thirdparties", *_PARTY]),
    _careful("mark_order_billed", "Use to mark a confirmed order as billed without making an invoice. Do not use to make an invoice (use create_invoice_from_order).",
             {"order_reference": _REF}, ["order_reference"], "commande.creer", "POST", "/orders/{id}/setinvoiced", ["GET /orders", "GET /orders/{id}", *_PARTY]),
    _careful("assign_contact", "Use to add a contact person of the customer to an order as the customer, billing or shipping contact. Not for quotes or invoices.",
             {"order_reference": _REF, "contact_name": s("Name of the person", "Meera Kulkarni"), "role": enum("Role on the order", ["customer", "billing", "shipping"])},
             ["order_reference", "contact_name"], "commande.creer", "POST", "/orders/{id}/contact/{contactid}/{type}", ["GET /orders", "GET /orders/{id}", "GET /contacts", "GET /orders/{id}/contacts", *_PARTY]),
    _careful("update_product", "Use to rename a product or change its description. Do not use for its price (use update_product_price) or its stock.",
             {"product": _PRODUCT, "new_name": s("New name", "Starter Kit Pro"), "description": s("New description", "with carry case")}, ["product"], "produit.creer", "PUT", "/products/{id}",
             ["GET /products", "GET /products/{id}", "GET /products/ref/{ref}"]),
]
