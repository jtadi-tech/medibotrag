"""Password hashing utilities (Argon2id)."""

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError

_hasher = PasswordHasher()


def hash_password(plain_password: str) -> str:
    """Return an Argon2id hash suitable for database storage."""
    return _hasher.hash(plain_password)


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Return True when the plaintext matches the stored hash."""
    try:
        _hasher.verify(password_hash, plain_password)
        return True
    except VerifyMismatchError:
        return False