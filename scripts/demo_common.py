"""Shared by the demo scripts: the one database they may touch, and the check that it is really a demo database."""

from __future__ import annotations

import subprocess
from pathlib import Path

ERP = Path("D:/ERP")
MYSQL = r"C:\xampp\mysql\bin\mysql.exe"
PHP = r"C:\xampp\php\php.exe"
ROOTCNF = "--defaults-extra-file=D:\\ERP\\secrets\\root.cnf"
DEMO_DB = "dolibarr_test"
INCLUDE = "include_path=D:/ERP/dolibarr-test/inc;.;C:/xampp/php/PEAR"
MARKER = "VOICE_DEMO_DB"
SCRIPTS = Path(__file__).resolve().parent


class NotADemoDatabase(SystemExit):
    pass


def sql(query: str, db: str | None = None) -> str:
    cmd = [MYSQL, ROOTCNF, "--default-character-set=utf8mb4", "-N", *([db] if db else []), "-e", query]
    r = subprocess.run(cmd, check=False, capture_output=True, text=True, encoding="utf-8")
    if r.returncode:
        raise SystemExit(f"database error: {r.stderr.strip()[:300]}")
    return r.stdout.strip()


def exists(db: str) -> bool:
    return bool(sql(f"SELECT 1 FROM information_schema.schemata WHERE schema_name='{db}'"))


def require_demo(db: str) -> None:
    """Refuse unless the database is the demo database AND carries the marker this project writes."""
    if db != DEMO_DB:
        raise NotADemoDatabase(f"refusing: {db!r} is not the demo database")
    if not exists(db) or sql(f"SELECT value FROM llx_const WHERE name='{MARKER}'", db) != "1":
        raise NotADemoDatabase(f"refusing: {db!r} is not marked as a demo database")


def php(script: str, **env: str) -> None:
    import os

    subprocess.run([PHP, "-d", INCLUDE, str(SCRIPTS / script)], check=True, env={**os.environ, **env})
