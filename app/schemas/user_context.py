"""Immutable authenticated user context for authorization and services."""

from __future__ import annotations

import uuid
from dataclasses import dataclass


@dataclass(frozen=True)
class UserContext:
    """Trusted identity and attributes for an authenticated request."""

    user_id: uuid.UUID
    email: str
    role: str
    department: str