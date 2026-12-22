"""Stored Dolibarr keys are encrypted and can be rotated."""

import pytest
from cryptography.fernet import Fernet

from dolibarr_mcp.security.crypto import DecryptError, Vault
from dolibarr_mcp.security.keys import KeyStore

OLD, NEW = Fernet.generate_key().decode(), Fernet.generate_key().decode()
PLAIN = "dolapikey-plain-value-123456"


def test_the_stored_blob_is_not_the_key(tmp_path):
    store = KeyStore(tmp_path / "k.db", Vault(OLD))
    store.put("7", PLAIN)
    assert PLAIN.encode() not in store.blob("7") and PLAIN.encode() not in (tmp_path / "k.db").read_bytes()
    assert store.get("7") == PLAIN and store.get("8") is None


def test_a_wrong_secret_cannot_read_it(tmp_path):
    KeyStore(tmp_path / "k.db", Vault(OLD)).put("7", PLAIN)
    with pytest.raises(DecryptError):
        KeyStore(tmp_path / "k.db", Vault(NEW)).get("7")


def test_rotation_keeps_reads_working_and_then_drops_the_old_secret(tmp_path):
    KeyStore(tmp_path / "k.db", Vault(OLD)).put("7", PLAIN)
    both = KeyStore(tmp_path / "k.db", Vault(NEW, previous=OLD))
    assert both.get("7") == PLAIN  # before re-encryption: no downtime
    assert both.rotate() == 1
    assert KeyStore(tmp_path / "k.db", Vault(NEW)).get("7") == PLAIN
    with pytest.raises(DecryptError):
        KeyStore(tmp_path / "k.db", Vault(OLD)).get("7")
