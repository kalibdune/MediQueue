"""Хеширование паролей через argon2id."""

from __future__ import annotations

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

_hasher = PasswordHasher()


def hash_password(plain: str) -> str:
    """Сгенерировать argon2id-хеш пароля."""
    return _hasher.hash(plain)


def verify_password(plain: str, hashed: str) -> bool:
    """True если plain соответствует hashed."""
    try:
        _hasher.verify(hashed, plain)
    except VerifyMismatchError:
        return False
    return True
