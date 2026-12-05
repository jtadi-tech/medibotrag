"""Construct UserContext from validated sessions and PostgreSQL user rows."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from app.models.user import User
from app.schemas.auth import SessionStatus
from app.schemas.user_context import UserContext
from app.services.authentication import AuthenticationService


def user_context_from_user(user: User) -> UserContext:
    return UserContext(
        user_id=user.id,
        email=user.email,
        role=user.role,
        department=user.department,
    )


def resolve_user_context(
    db: Session,
    auth: AuthenticationService,
    *,
    session_token: str | None,
) -> UserContext | None:
    """
    Validate the session token and build context from the current PostgreSQL row.

    Returns None for missing, invalid, expired, revoked, or inactive users.
    """
    if not session_token:
        return None

    validation = auth.validate_session(db, session_token=session_token)
    if validation.status is not SessionStatus.VALID or validation.user is None:
        return None

    user = db.get(User, validation.user.id)
    if user is None or not user.is_active:
        return None

    return user_context_from_user(user)


def load_user_context_for_user_id(db: Session, user_id: uuid.UUID) -> UserContext | None:
    """Build context from a user id when the account is active."""
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        return None
    return user_context_from_user(user)