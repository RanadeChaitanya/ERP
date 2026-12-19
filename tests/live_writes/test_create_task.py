"""Live test of the create_task tool on the throwaway demo instance: preview, do it, check the record."""

from datetime import datetime

import pytest

from .common import create, extras, undo

pytestmark = pytest.mark.skip(reason="module switched off in the sales-flow MVP")


def test_create_task(test_client, data):
    c = test_client
    p, tid = create(c, "create_task", {"project_reference": data["project"], "title": "Live test task", "due_date": "2027-03-05"})
    r = c.get(f"/tasks/{tid}")
    print("DOLIBARR SET:", extras(r, p.body))
    assert r["label"] == "Live test task" and str(r["fk_project"]) == str(p.body["fk_project"])
    assert datetime.fromtimestamp(int(r["date_end"])).date().isoformat() == "2027-03-05"
    undo(c, "task", tid, "create_task")
    assert c.get(f"/tasks/{tid}") is None
