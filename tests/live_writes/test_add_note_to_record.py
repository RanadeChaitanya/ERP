"""Live test of the add_note_to_record tool on the throwaway demo instance: preview, do it, check the record."""


from .common import create, draft_order, undo


def test_add_note_keeps_earlier_text_on_all_three_draft_types(test_client, data):
    c = test_client
    line = [{"product": data["product"], "quantity": 1}]
    made = []
    _, oid = draft_order(c, data, 1)
    made.append(("order", "/orders", oid, "order"))
    _, qid = create(c, "create_draft_quote", {"customer_name": data["customer"], "lines": line})
    made.append(("quote", "/proposals", qid, "proposal"))
    iid = str(c.request("POST", "/invoices", {"socid": int(data["customer_id"]), "lines": [{"fk_product": int(data["product_id"]), "qty": 1, "subprice": 10}]}))
    made.append(("invoice", "/invoices", iid, "invoice"))
    failures = {}
    for kind, res, rid, rtype in made:
        ref = c.get(f"{res}/{rid}")["ref"]
        try:
            for text in ("first note", "second note"):
                p, _ = create(c, "add_note_to_record", {"record_type": kind, "record_reference": ref, "note_text": text})
            saved = c.get(f"{res}/{rid}")["note_private"].replace("\r\n", "\n")
            assert saved == "first note\nsecond note", saved
        except Exception as e:
            failures[kind] = str(e)[:200]
        finally:
            undo(c, rtype, rid, "add_note_to_record")
    assert not failures, failures


def test_add_note_refuses_a_non_draft(test_client, data):
    import pytest

    from dolibarr_mcp.handlers.writes import Refused, prepare

    ref = test_client.get("/orders", limit=1, sqlfilters="(t.fk_statut:=:3)")[0]["ref"]
    with pytest.raises(Refused):
        prepare(test_client, "add_note_to_record", {"record_type": "order", "record_reference": ref, "note_text": "x"})
