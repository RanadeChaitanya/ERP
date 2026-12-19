"""Live test of the reschedule_event tool on the throwaway demo instance: preview, do it, check the record."""

import time

from .common import create


def test_reschedule_event(test_client):
    c = test_client
    title = f"Voice visit {int(time.time())}"
    _, eid = create(c, "create_agenda_event", {"title": title, "start": "2027-02-01 10:00"})
    before = c.get(f"/agendaevents/{eid}")
    create(c, "reschedule_event", {"title": title, "start": "2027-02-03"})
    after = c.get(f"/agendaevents/{eid}")
    assert int(after["datep"]) - int(before["datep"]) == 2 * 86400
    c.request("DELETE", f"/agendaevents/{eid}")
