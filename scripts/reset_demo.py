"""Restores the demo instance: database dolibarr_test from the seeded dump, its conf.php and documents dir, demo users and data.
Refuses an existing database that is not marked as a demo database. First ever setup on a machine: --init (only if absent).
Never touches the real `dolibarr` database or dolibarr-src."""

import re
import sqlite3
import subprocess
import sys
import time

from demo_common import DEMO_DB, ERP, MARKER, MYSQL, ROOTCNF, exists, require_demo, sql

started = time.monotonic()
if exists(DEMO_DB):
    require_demo(DEMO_DB)
elif "--init" not in sys.argv:
    raise SystemExit(f"{DEMO_DB} does not exist. Run with --init to create it.")

DUMP = ERP / "backups" / "dolibarr_final-seeded.sql"
BASE = ERP / "dolibarr-test"
real = (ERP / "dolibarr-src" / "htdocs" / "conf" / "conf.php").read_text(encoding="utf-8")
user = re.search(r"\$dolibarr_main_db_user='([^']*)'", real).group(1)

sql(f"DROP DATABASE IF EXISTS {DEMO_DB}; CREATE DATABASE {DEMO_DB} CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;")
for host in ("localhost", "127.0.0.1"):
    sql(f"GRANT ALL PRIVILEGES ON {DEMO_DB}.* TO '{user}'@'{host}'; FLUSH PRIVILEGES;")
with open(DUMP, "rb") as dump:
    subprocess.run([MYSQL, ROOTCNF, DEMO_DB, "--default-character-set=utf8mb4"], stdin=dump, check=True)
sql(f"REPLACE INTO llx_const (name, value, type, visible, entity) VALUES ('{MARKER}', '1', 'chaine', 0, 1)", DEMO_DB)
conf = real
conf = re.sub(r"(\$dolibarr_main_db_name=)'[^']*'", r"\1'dolibarr_test'", conf)
conf = re.sub(r"(\$dolibarr_main_url_root=)'[^']*'", r"\1'http://localhost:8081'", conf)
conf = re.sub(r"(\$dolibarr_main_data_root=)(['\"])[^'\"]*\2", r"\1'D:/ERP/dolibarr-test/documents'", conf)
conf = re.sub(r"(\$dolibarr_main_url_root=)(['\"])[^'\"]*\2", r"\1'http://localhost:8081'", conf)
assert "dolibarr-documents" not in conf and "dolibarr_test" in conf and "8081" in conf, "test conf still points at the real instance"
(BASE / "inc" / "conf").mkdir(parents=True, exist_ok=True)
(BASE / "documents").mkdir(exist_ok=True)
(BASE / "documents" / "api" / "temp").mkdir(parents=True, exist_ok=True)
(BASE / "documents" / "install.lock").write_text("", encoding="utf-8")
(BASE / "inc" / "conf" / "conf.php").write_text(conf, encoding="utf-8")
print("test instance ready: db=dolibarr_test, conf=", BASE / "inc" / "conf" / "conf.php")
subprocess.run([sys.executable, str(__import__("pathlib").Path(__file__).with_name("seed_demo_data.py"))], check=True)
# forget what was done before the reset, so "undo that" cannot reach a new record. Emptied, not deleted: the service may hold the file open
actions = sqlite3.connect(ERP / "voice-layer" / "var" / "actions.db")
with actions:
    for (table,) in actions.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('undo_ledger','executed')").fetchall():
        actions.execute(f"DELETE FROM {table}")
actions.close()
print(f"demo reset done in {time.monotonic() - started:.1f}s")
