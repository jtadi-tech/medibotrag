"""Argon2id password helpers."""

from app.core.passwords import hash_password, verify_password


def test_hash_password_is_not_plaintext() -> None:
    plain = "local-dev-only-password"
    stored = hash_password(plain)
    assert stored != plain
    assert stored.startswith("$argon2")


def test_verify_password_accepts_correct_plaintext() -> None:
    plain = "another-test-password"
    assert verify_password(plain, hash_password(plain))


def test_verify_password_rejects_wrong_plaintext() -> None:
    assert not verify_password("wrong", hash_password("correct"))