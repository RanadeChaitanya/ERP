"""Live test of the create_pdf tool on the throwaway demo instance: preview, do it, check the record."""

from .common import create


def test_create_pdf_of_a_validated_invoice(test_client, data):
    c = test_client
    inv = next(i for i in c.get("/invoices", limit=20, status="unpaid") if not i["ref"].startswith("("))
    p, out = create(c, "create_pdf", {"record_type": "invoice", "record_reference": inv["ref"]})
    print("RESULT:", out[:120], "| opens", p.open)
    assert inv["ref"] in out and f"id={inv['id']}" in p.open and "presend" in p.open
