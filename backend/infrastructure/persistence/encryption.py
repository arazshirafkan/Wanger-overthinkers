"""Column type that encrypts on write and decrypts on read.

`Database.account()` sets the cipher. Without it, touching a private column fails, so content
cannot be stored unencrypted by accident.
"""

from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING

from sqlalchemy import LargeBinary
from sqlalchemy.engine import Dialect
from sqlalchemy.types import TypeDecorator

from backend.core.crypto import Cipher

if TYPE_CHECKING:
    from collections.abc import Iterator

_cipher: ContextVar[Cipher] = ContextVar("account_cipher")


@contextmanager
def use_cipher(cipher: Cipher) -> Iterator[None]:
    token = _cipher.set(cipher)
    try:
        yield
    finally:
        _cipher.reset(token)


class EncryptedText(TypeDecorator[str]):
    impl = LargeBinary
    cache_ok = True

    def process_bind_param(self, value: str | None, dialect: Dialect) -> bytes | None:
        return None if value is None else _cipher.get().encrypt(value)

    def process_result_value(self, value: bytes | None, dialect: Dialect) -> str | None:
        return None if value is None else _cipher.get().decrypt(value)
