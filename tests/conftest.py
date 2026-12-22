"""Shared fixtures. Live tests use ONLY the throwaway instance on port 8081 (database dolibarr_test)."""

import json
import re
import socket
from pathlib import Path

import pytest

from dolibarr_mcp.dolibarr.client import DolibarrClient

TEST_URL = "http://127.0.0.1:8081/api/index.php"
URL = TEST_URL
DEMO_USERS = Path("D:/ERP/secrets/demo-users.txt")


def _key() -> str:
    return re.search(r"api_key\s*=\s*(\S+)", open("D:/ERP/secrets/dolibarr-admin.txt").read()).group(1)


def _up() -> bool:
    try:
        socket.create_connection(("127.0.0.1", 8081), timeout=2).close()
        return True
    except OSError:
        return False


@pytest.fixture(scope="session")
def test_client():
    if not _up():
        pytest.skip("throwaway test instance (port 8081) is not running")
    c = DolibarrClient(_key(), TEST_URL)
    assert c.get("/status")["success"]["code"] == 200
    yield c
    c.close()


@pytest.fixture(scope="session")
def passwords():
    """The demo users' passwords (never printed). Skips when the throwaway instance is not running."""
    if not _up():
        pytest.skip("demo instance (port 8081) is not running")
    return json.loads(DEMO_USERS.read_text(encoding="utf-8"))
