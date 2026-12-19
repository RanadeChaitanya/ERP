"""Live test of the create_agenda_event tool on the throwaway demo instance: preview, do it, check the record."""

from datetime import datetime

from .common import create, extras, undo


def test_create_agenda_event(test_client, data):
    c = test_client
    p, eid = create(
        c, "create_agenda_event", {"title": "Live test visit", "start": "2027-03-02 10:00", "duration_minutes": 30, "event_type": "visit", "customer_name": data["customer"]}
    )
    r = c.get(f"/agendaevents/{eid}")
    print("DOLIBARR SET:", extras(r, p.body))
    assert r["label"] == "Live test visit" and str(r["socid"]) == data["customer_id"] and r["type_code"] == "AC_RDV"
    assert datetime.fromtimestamp(int(r["datep"])).strftime("%Y-%m-%d %H:%M") == "2027-03-02 10:00"
    assert int(r["datef"]) - int(r["datep"]) == 1800
    undo(c, "agenda_event", eid, "create_agenda_event")
    assert c.get(f"/agendaevents/{eid}") is None
