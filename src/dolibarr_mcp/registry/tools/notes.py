"""Tool definition for adding a note to an order, quote or invoice."""

from ._base import UndoRecipe, drafts, enum, ep, obj, s, tool

add_note_to_record = tool(
    "add_note_to_record",
    "Use to add a short private note to a DRAFT order, quote or invoice. "
    "Do not use to add a calendar event or to change any other field.",
    obj({"record_type": enum("What kind of record the note goes on", ["order", "quote", "invoice"]),
         "record_reference": s("Reference of the draft document", "CO2606-0012"),
         "note_text": s("The note, in the person's own words", "Parent requested a call back on Monday")},
        ["record_type", "record_reference", "note_text"]),
    **drafts(enabled=True, status="callable",
              required_rights=["commande.creer"],
             dolibarr_endpoint=ep("PUT", "/orders/{id}"),
             supporting_endpoints=[ep("PUT", "/proposals/{id}"), ep("PUT", "/invoices/{id}"),
                                   ep("GET", "/orders/{id}"), ep("GET", "/proposals/{id}"), ep("GET", "/invoices/{id}"), ep("GET", "/orders"), ep("GET", "/proposals"), ep("GET", "/invoices")],
             validators=["record_exists", "note_not_empty"],
             preview_template="Add this private note to {record_type} {record_reference}: \"{note_text}\"",
             undo_recipe=UndoRecipe(endpoint=ep("PUT", "/orders/{id}"), id_from="result", only_if="restore the previous note text saved before the write"),
             notes="Read note_private, append, write back, then re-read and confirm the earlier text survived. Draft documents only. Rights depend on record_type: order commande.creer, quote propal.creer, invoice facture.creer."),
)
TOOLS = [add_note_to_record]
