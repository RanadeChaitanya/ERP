"""Shared fixtures. Live tests use ONLY the throwaway instance on port 8081 (database dolibarr_test)."""

import re
import socket

import pytest

from app.dolibarr.client import DolibarrClient

TEST_URL = "http://127.0.0.1:8081/api/index.php"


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
