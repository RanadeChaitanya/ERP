"""Opens a Dolibarr screen for the person. No Dolibarr call is made: the panel asks the Dolibarr page it sits in to go there, and
Dolibarr itself decides, with the person's own login, whether the screen may be shown."""

from __future__ import annotations

from .reads import ReadResult

# screen -> (words for the person, Dolibarr path). Every path must also match ALLOWED in dolibarr-module/voice/js/voice.js.
SCREENS = {
    "home": ("the Dolibarr home page", "/index.php"),
    "customers": ("the customer list", "/societe/list.php?type=c"),
    "new_customer": ("the new customer form", "/societe/card.php?action=create&type=c"),
    "products": ("the product list", "/product/list.php"),
    "stock": ("the stock levels", "/product/stock/list.php"),
    "stock_movements": ("the stock movements", "/product/stock/movement_list.php"),
    "quotes": ("the quote list", "/comm/propal/list.php"),
    "new_quote": ("the new quote form", "/comm/propal/card.php?action=create"),
    "orders": ("the order list", "/commande/list.php"),
    "new_order": ("the new order form", "/commande/card.php?action=create"),
    "invoices": ("the invoice list", "/compta/facture/list.php"),
    "unpaid_invoices": ("the unpaid invoices", "/compta/facture/list.php?search_status=1"),
    "new_invoice": ("the new invoice form", "/compta/facture/card.php?action=create"),
    "bank": ("the bank accounts", "/compta/bank/list.php"),
    "bank_transfer": ("the bank transfer form", "/compta/bank/transfer.php"),
    "agenda": ("the agenda", "/comm/action/index.php"),
}


def open_screen(c, a):
    words, path = SCREENS[a["screen"]]
    return ReadResult(f"Opening {words} in Dolibarr.", f"Opening {words}.", link=path)


HANDLERS = {"open_screen": open_screen}
