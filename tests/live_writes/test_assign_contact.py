"""Live test of the assign_contact tool on the throwaway demo instance: preview, do it, check the record."""

from .common import create, delete_order, draft_order


def test_add_a_contact_to_an_order(test_client, data):
    c = test_client
    create(c, "create_contact", {"customer_name": data["customer"], "last_name": "Testcontact", "first_name": "Tia"})
    _, oid = draft_order(c, data)
    create(c, "assign_contact", {"order_reference": c.get(f"/orders/{oid}")["ref"], "contact_name": "Tia Testcontact", "role": "billing"})
    assert c.get(f"/orders/{oid}/contacts")
    delete_order(c, oid)
    for x in c.get("/contacts", sqlfilters="(t.lastname:like:'Testcontact')") or []:
        c.request("DELETE", f"/contacts/{x['id']}")
