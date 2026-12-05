"""Development seed logic (no database)."""

import uuid
from unittest.mock import MagicMock

import pytest

from app.core.config import Settings
from app.db.dev_seed import SeedConfigurationError, seed_dev_user
from app.models.user import User


def _settings(**overrides: object) -> Settings:
    base = {
        "_env_file": None,
        "seed_dev_user_email": "seed.test@medibot.local",
        "seed_dev_user_password": "unit-test-password",
        "seed_dev_user_full_name": "Seed Test",
        "seed_dev_user_role": "doctor",
        "seed_dev_user_department": "Clinical",
        "seed_dev_user_initials": "ST",
    }
    base.update(overrides)
    return Settings(**base)


def test_seed_requires_password() -> None:
    session = MagicMock()
    with pytest.raises(SeedConfigurationError):
        seed_dev_user(session, settings=_settings(seed_dev_user_password=""))


def test_seed_skips_when_user_already_exists() -> None:
    existing_id = uuid.uuid4()
    existing = User(
        id=existing_id,
        email="seed.test@medibot.local",
        password_hash="x",
        full_name="Seed Test",
        role="doctor",
        department="Clinical",
        initials="ST",
        is_active=True,
    )
    session = MagicMock()
    session.scalar.return_value = existing

    result = seed_dev_user(session, settings=_settings())

    assert result.created is False
    assert result.user_id == existing_id
    session.add.assert_not_called()
    session.commit.assert_not_called()