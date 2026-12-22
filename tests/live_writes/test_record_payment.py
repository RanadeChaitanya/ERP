"""Live test of the record_payment tool on the throwaway demo instance: preview, do it, check the record."""


import pytest

from .common import create


def test_record_part_payment_then_reverse(test_client, data):
    c = test_client
    iid = str(c.request("POST", "/invoices", {"socid": int(data["customer_id"]), "lines": [{"fk_product": int(data["product_id"]), "qty": 4, "subprice": 100}]}))
    c.request("POST", f"/invoices/{iid}/validate", {"idwarehouse": 0, "notrigger": 0})
    inv = c.get(f"/invoices/{iid}")
    total = float(inv["total_ttc"])
    p, _ = create(c, "record_payment", {"invoice_reference": inv["ref"], "amount": 100, "payment_method": "cheque", "bank_account": data["bank"]})
    pays = c.get(f"/invoices/{iid}/payments")
    after = c.get(f"/invoices/{iid}")
    print("SIDE EFFECTS: payments", pays, "| paye", after.get("paye"), "| remaintopay", after.get("remaintopay"))
    assert len(pays) == 1 and float(pays[0]["amount"]) == 100 and pays[0]["type"] == "CHQ"
    assert str(after.get("paye")) == "0" and abs(float(after["remaintopay"]) - (total - 100)) < 0.01
    assert "100.00" in p.preview and data["bank"] in p.preview


def test_record_payment_refuses_overpayment_and_unknown_method(test_client, data):
    from dolibarr_mcp.handlers.writes import NeedsAnswer, Refused, prepare

    inv = test_client.get("/invoices", status="unpaid", limit=1)[0]
    with pytest.raises(Refused):
        prepare(test_client, "record_payment", {"invoice_reference": inv["ref"], "amount": 10**9, "payment_method": "cash", "bank_account": data["bank"]})
    with pytest.raises(NeedsAnswer):
        prepare(test_client, "record_payment", {"invoice_reference": inv["ref"], "amount": 1, "payment_method": "bitcoin", "bank_account": data["bank"]})


def test_record_payment_can_be_undone(test_client, data):
    c = test_client
    iid = str(c.request("POST", "/invoices", {"socid": int(data["customer_id"]), "lines": [{"fk_product": int(data["product_id"]), "qty": 1, "subprice": 100}]}))
    c.request("POST", f"/invoices/{iid}/validate", {"idwarehouse": 0, "notrigger": 0})
    create(c, "record_payment", {"invoice_reference": c.get(f"/invoices/{iid}")["ref"], "amount": 50, "payment_method": "cash", "bank_account": data["bank"]})
    pay = c.get(f"/invoices/{iid}/payments")[0]
    pid = c.get("/paiements", sqlfilters=f"(t.ref:=:'{pay['ref']}')")[0]["id"]
    c.request("DELETE", f"/paiements/{pid}")
    assert not c.get(f"/invoices/{iid}/payments")
