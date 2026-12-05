"""Authentication service data shapes (not HTTP or template contracts)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime
from enum import Enum


class SessionStatus(str, Enum):
    VALID = "valid"
    MISSING = "missing"
    REVOKED = "revoked"
    EXPIRED = "expired"


@dataclass(frozen=True)
class AuthUser:
    id: uuid.UUID
    email: str
    full_name: str
    role: str
    department: str
    initials: str


@dataclass(frozen=True)
class LoginResult:
    session_token: str
    expires_at: datetime
    user: AuthUser


@dataclass(frozen=True)
class SessionValidationResult:
    status: SessionStatus
    user: AuthUser | None = None
    session_id: uuid.UUID | None = None