"""Encryption of private content before it reaches the database.

Each account has its own data key, stored encrypted ("wrapped") with the master key from the
environment. A stolen database or backup is unreadable without the master key, and deleting an
account's key makes copies of its data useless.
"""

import base64
import binascii
import os
from uuid import UUID

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

_NONCE_BYTES = 12
_KEY_BYTES = 32


class DecryptionError(Exception):
    pass


def decode_master_key(value: str) -> bytes:
    try:
        key = base64.b64decode(value, validate=True)
    except binascii.Error:
        key = b""
    if len(key) != _KEY_BYTES:
        raise ValueError("Must be 32 random bytes in base64: openssl rand -base64 32")
    return key


def _encrypt(key: bytes, data: bytes, context: bytes) -> bytes:
    nonce = os.urandom(_NONCE_BYTES)
    return nonce + AESGCM(key).encrypt(nonce, data, context)


def _decrypt(key: bytes, data: bytes, context: bytes) -> bytes:
    try:
        return AESGCM(key).decrypt(data[:_NONCE_BYTES], data[_NONCE_BYTES:], context)
    except (InvalidTag, ValueError):
        raise DecryptionError("Wrong DATA_ENCRYPTION_KEY or damaged data") from None


class Cipher:
    """Encrypts the text of one account."""

    def __init__(self, key: bytes) -> None:
        self._key = key

    def encrypt(self, text: str) -> bytes:
        return _encrypt(self._key, text.encode(), b"content")

    def decrypt(self, data: bytes) -> str:
        return _decrypt(self._key, data, b"content").decode()


class KeyRing:
    def __init__(self, master_key: bytes) -> None:
        self._master_key = master_key

    def new_wrapped_key(self, account_id: UUID) -> bytes:
        return self.wrap(account_id, os.urandom(_KEY_BYTES))

    def wrap(self, account_id: UUID, key: bytes) -> bytes:
        return _encrypt(self._master_key, key, account_id.bytes)

    def unwrap(self, account_id: UUID, wrapped: bytes) -> bytes:
        return _decrypt(self._master_key, wrapped, account_id.bytes)

    def cipher(self, account_id: UUID, wrapped: bytes) -> Cipher:
        return Cipher(self.unwrap(account_id, wrapped))
