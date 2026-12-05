"""Session token helpers."""

from app.core.session_tokens import generate_session_token, hash_session_token


def test_hash_session_token_is_deterministic() -> None:
    raw = "example-session-token"
    assert hash_session_token(raw) == hash_session_token(raw)


def test_generate_session_token_produces_unique_values() -> None:
    tokens = {generate_session_token() for _ in range(20)}
    assert len(tokens) == 20