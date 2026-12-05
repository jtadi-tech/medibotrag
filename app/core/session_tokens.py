"""Opaque session token generation and hashing (raw tokens never persisted)."""

import hashlib
import secrets


def generate_session_token() -> str:
    """Return a URL-safe opaque token for cookie transport in a later phase."""
    return secrets.token_urlsafe(32)


def hash_session_token(raw_token: str) -> str:
    """Return a SHA-256 hex digest stored in user_sessions.token_hash."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()