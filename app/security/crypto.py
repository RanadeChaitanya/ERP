"""Authenticated encryption for stored keys (Fernet: AES-128-CBC + HMAC-SHA256), with a second secret during rotation."""

from __future__ import annotations

from cryptography.fernet import Fernet, InvalidToken, MultiFernet


class DecryptError(Exception):
    """The stored blob cannot be read with the configured secret(s)."""


class Vault:
    def __init__(self, secret: str, previous: str | None = None):
        self._fernet = MultiFernet([Fernet(s) for s in (secret, previous) if s])

    def seal(self, plain: str) -> bytes:
        return self._fernet.encrypt(plain.encode())

    def open(self, blob: bytes) -> str:
        try:
            return self._fernet.decrypt(blob).decode()
        except InvalidToken as e:
            raise DecryptError("stored key cannot be decrypted with the current secret") from e

    def reseal(self, blob: bytes) -> bytes:
        """Re-encrypt under the primary secret."""
        try:
            return self._fernet.rotate(blob)
        except InvalidToken as e:
            raise DecryptError("stored key cannot be decrypted with the current secret") from e
