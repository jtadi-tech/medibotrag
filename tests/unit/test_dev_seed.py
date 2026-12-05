"""Development seed logic (no database)."""

import uuid
from unittest.mock import MagicMock

import pytest

from app.core.config import Settings
from app.db.dev_seed import (
    DEV_SEED_ACCOUNTS,
    SeedConfigurationError,
    ensure_dev_user,
    seed_dev_users,
)
from app.models.user import User


def test_seed_requires_password() -> None:
    session = MagicMock()
    with pytest.raises(SeedConfigurationError):
        seed_dev_users(session, settings=Settings(_env_file=None, seed_dev_user_password=""))


def test_seed_dev_users_uses_all_role_accounts() -> None:
    session = MagicMock()
    session.scalar.return_value = None

    results = seed_dev_users(
        session,
        settings=Settings(_env_file=None, seed_dev_user_password="unit-test-password"),
    )

    assert len(results) == len(DEV_SEED_ACCOUNTS)
    assert session.add.call_count == len(DEV_SEED_ACCOUNTS)
    assert session.commit.call_count == len(DEV_SEED_ACCOUNTS)


def test_ensure_dev_user_skips_when_user_already_exists() -> None:
    existing_id = uuid.uuid4()
    existing = User(
        id=existing_id,
        email="doctor@medibot.local",
        password_hash="x",
        full_name="Doctor User",
        role="doctor",
        department="Clinical",
        initials="DR",
        is_active=True,
    )
    session = MagicMock()
    session.scalar.return_value = existing

    result = ensure_dev_user(
        session,
        email="doctor@medibot.local",
        password="unit-test-password",
        full_name="Doctor User",
        role="doctor",
        department="Clinical",
        initials="DR",
    )

    assert result.created is False
    assert result.user_id == existing_id
    session.add.assert_not_called()
    session.commit.assert_not_called()