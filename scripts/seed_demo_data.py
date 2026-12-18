"""Adds what the demo and tests need on top of the seeded dump: login API on, voice demo users with rights, two
similar-named customers, the Accounting module. Safe to run again. Demo database only.

Passwords are generated once into D:/ERP/secrets/demo-users.txt (outside the repository) and never printed."""

from __future__ import annotations

import json
import secrets
import subprocess
import sys
from pathlib import Path

from demo_common import DEMO_DB, ERP, php, require_demo

LOGINS = ("demo_sales", "demo_warehouse", "demo_accountant", "demo_admin", "demo_release", "demo_norights")
FILE = ERP / "secrets" / "demo-users.txt"

require_demo(DEMO_DB)
passwords = json.loads(FILE.read_text(encoding="utf-8")) if FILE.exists() else {}
for login in LOGINS:
    passwords.setdefault(login, secrets.token_urlsafe(18) + "aA1!")
FILE.write_text(json.dumps(passwords, indent=1), encoding="utf-8")
php("demo_setup.php", VOICE_DEMO_PASSWORDS=json.dumps(passwords))
php("enable_accounting.php")  # creates a table bank payments read, even with the module off again
php("demo_trim_modules.php")  # sales-flow MVP only
subprocess.run([sys.executable, str(Path(__file__).with_name("install_dolibarr_module.py"))], check=True)  # the module files, then switched on here only
php("enable_voice_module.php")
