import sqlite3

import pytest

from app.audit.store import AuditLog

from .conftest import USER  # noqa: F401


def test_the_chain_verifies_and_shows_tampering(tmp_path):
    log = AuditLog(tmp_path / "a.db")
    for n in range(3):
        log.append("request", "7", "asha", said=f"number {n}, mail a@b.example")
    assert log.verify() is None
    assert "a@b.example" not in str(log.recent())
    for statement in ("UPDATE events SET login='x'", "DELETE FROM events"):
        with pytest.raises(sqlite3.IntegrityError):
            log.db.execute(statement)
    log.db.execute("DROP TRIGGER events_no_update")  # someone with the file can do this; the chain still tells
    log.db.execute("UPDATE events SET detail='{}' WHERE seq=2")
    assert log.verify() == 2
    assert log.report()["chain_ok"] is False


def test_only_admin_and_auditor_read_the_viewer(signed_in):
    assert signed_in.get("/admin/audit").status_code == 403
