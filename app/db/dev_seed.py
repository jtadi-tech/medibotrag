"""Development data seeding (backend only; never imported from presentation)."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.authorization.policy import (
    ROLE_ADMIN,
    ROLE_BILLING,
    ROLE_CLINICAL,
    ROLE_NURSE,
    ROLE_TECHNICIAN,
)
from app.core.config import Settings
from app.core.passwords import hash_password
from app.models.user import User


class SeedConfigurationError(ValueError):
    """Raised when seed environment configuration is invalid."""


@dataclass(frozen=True)
class DevSeedAccount:
    """Canonical local development login for one application role."""

    email: str
    role: str
    full_name: str
    department: str
    initials: str


DEV_SEED_ACCOUNTS: tuple[DevSeedAccount, ...] = (
    DevSeedAccount(
        "admin@medibot.local",
        ROLE_ADMIN,
        "Admin User",
        "Executive / IT",
        "AD",
    ),
    DevSeedAccount(
        "doctor@medibot.local",
        ROLE_CLINICAL,
        "Doctor User",
        "Clinical",
        "DR",
    ),
    DevSeedAccount(
        "nurse@medibot.local",
        ROLE_NURSE,
        "Nurse User",
        "Clinical",
        "NR",
    ),
    DevSeedAccount(
        "billing@medibot.local",
        ROLE_BILLING,
        "Billing User",
        "Billing & Insurance",
        "BI",
    ),
    DevSeedAccount(
        "technician@medibot.local",
        ROLE_TECHNICIAN,
        "Technician User",
        "Medical Equipment",
        "TE",
    ),
)

CANONICAL_DEV_EMAILS: frozenset[str] = frozenset(
    account.email for account in DEV_SEED_ACCOUNTS
)


@dataclass(frozen=True)
class SeedDevUserResult:
    user_id: uuid.UUID
    email: str
    created: bool


def ensure_dev_user(
    session: Session,
    *,
    email: str,
    password: str,
    full_name: str,
    role: str,
    department: str,
    initials: str,
    sync_password_if_exists: bool = False,
) -> SeedDevUserResult:
    """
    Insert one development user when absent.

    Idempotent: a second run with the same email leaves the existing row unchanged.
    """
    normalized = email.strip().lower()
    if not password:
        raise SeedConfigurationError(
            "A non-empty password is required to create a development user.",
        )

    existing = session.scalar(select(User).where(User.email == normalized))
    if existing is not None:
        if sync_password_if_exists:
            existing.password_hash = hash_password(password)
            session.commit()
        return SeedDevUserResult(
            user_id=existing.id,
            email=existing.email,
            created=False,
        )

    user = User(
        email=normalized,
        password_hash=hash_password(password),
        full_name=full_name,
        role=role,
        department=department,
        initials=initials,
        is_active=True,
    )
    session.add(user)
    session.commit()
    session.refresh(user)
    return SeedDevUserResult(user_id=user.id, email=user.email, created=True)


def seed_dev_users(session: Session, *, settings: Settings) -> list[SeedDevUserResult]:
    """Ensure one login exists per known role (shared password from settings)."""
    password = settings.seed_dev_user_password
    if not password:
        raise SeedConfigurationError(
            "SEED_DEV_USER_PASSWORD must be set in the environment to run the seed.",
        )

    results: list[SeedDevUserResult] = []
    for account in DEV_SEED_ACCOUNTS:
        results.append(
            ensure_dev_user(
                session,
                email=account.email,
                password=password,
                full_name=account.full_name,
                role=account.role,
                department=account.department,
                initials=account.initials,
                sync_password_if_exists=True,
            ),
        )
    return results


def prune_extraneous_dev_users(session: Session) -> int:
    """
    Remove leftover test and non-canonical @medibot.local users.

    Keeps only DEV_SEED_ACCOUNTS emails on the medibot.local domain.
    """
    users = list(
        session.scalars(
            select(User).where(
                or_(
                    User.email.like("%@test.local"),
                    User.email.like("pytest-%"),
                    (
                        User.email.like("%@medibot.local")
                        & User.email.not_in(CANONICAL_DEV_EMAILS)
                    ),
                ),
            ),
        ),
    )
    if not users:
        return 0

    for user in users:
        session.delete(user)
    session.commit()
    return len(users)


def count_users_with_email(session: Session, email: str) -> int:
    """Return how many users exist for an email (helper for tests)."""
    normalized = email.strip().lower()
    return session.scalar(
        select(func.count()).select_from(User).where(User.email == normalized),
    ) or 0