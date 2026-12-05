"""Development data seeding (backend only; never imported from presentation)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.passwords import hash_password
from app.models.user import User


class SeedConfigurationError(ValueError):
    """Raised when seed environment configuration is invalid."""


@dataclass(frozen=True)
class SeedDevUserResult:
    user_id: uuid.UUID
    email: str
    created: bool


def seed_dev_user(session: Session, *, settings: Settings) -> SeedDevUserResult:
    """
    Insert one development user when absent.

    Idempotent: a second run with the same email leaves the existing row unchanged.
    """
    email = settings.seed_dev_user_email.strip().lower()
    password = settings.seed_dev_user_password
    if not password:
        raise SeedConfigurationError(
            "SEED_DEV_USER_PASSWORD must be set in the environment to run the seed.",
        )

    existing = session.scalar(select(User).where(User.email == email))
    if existing is not None:
        return SeedDevUserResult(
            user_id=existing.id,
            email=existing.email,
            created=False,
        )

    user = User(
        email=email,
        password_hash=hash_password(password),
        full_name=settings.seed_dev_user_full_name,
        role=settings.seed_dev_user_role,
        department=settings.seed_dev_user_department,
        initials=settings.seed_dev_user_initials,
        is_active=True,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return SeedDevUserResult(user_id=user.id, email=user.email, created=True)


def count_users_with_email(session: Session, email: str) -> int:
    """Return how many users exist for an email (helper for tests)."""
    normalized = email.strip().lower()
    return session.scalar(
        select(func.count()).select_from(User).where(User.email == normalized),
    ) or 0