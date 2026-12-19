"""Tool definition for opening a Dolibarr screen. It changes nothing."""
from ...handlers.navigate import SCREENS
from ._base import enum, ep, obj, reads, tool

open_screen = tool(
    "open_screen",
    "Use when the person wants to see, open or go to a Dolibarr screen: a list, the stock levels, the bank accounts, the agenda, or a form to enter a new customer, quote, order or invoice. "
    "Do not use to look up, change or create anything yourself.",
    obj({"screen": enum("Which screen", list(SCREENS))}, ["screen"]),
    **reads(required_rights=["societe.lire"], dolibarr_endpoint=ep("GET", "/thirdparties"),
            notes="Makes no call to Dolibarr: the panel asks the Dolibarr page it is shown in to go to the screen."),
)
TOOLS = [open_screen]
