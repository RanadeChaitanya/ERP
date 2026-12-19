"""Live test of the create_contact tool on the throwaway demo instance: preview, do it, check the record."""


from .common import create, extras, undo


def test_create_contact(test_client, data):
    c = test_client
    p, cid = create(c, "create_contact", {"customer_name": data["customer"], "first_name": "Test", "last_name": "Contactperson", "phone": "9800000001", "email": "t@example.com"})
    r = c.get(f"/contacts/{cid}")
    print("DOLIBARR SET:", extras(r, p.body))
    assert (r["firstname"], r["lastname"], r["phone_pro"], r["email"], str(r["socid"])) == ("Test", "Contactperson", "9800000001", "t@example.com", data["customer_id"])
    undo(c, "contact", cid, "create_contact")
    assert c.get(f"/contacts/{cid}") is None
