"""Development seed against PostgreSQL."""

import os
import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.core.passwords import verify_password
from app.db.dev_seed import count_users_with_email, seed_dev_user
from app.db.session import get_engine, get_session_factory
from app.models.user import User


def _database_available() -> bool:
    try:
        from sqlalchemy import text

        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except OperationalError:
        return False


pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(
        not _database_available(),
        reason="PostgreSQL not available (set DATABASE_URL and run migrations)",
    ),
]


@pytest.fixture
def seed_settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    email = f"pytest-seed-{uuid.uuid4()}@test.local"
    monkeypatch.setenv("SEED_DEV_USER_EMAIL", email)
    monkeypatch.setenv("SEED_DEV_USER_PASSWORD", "integration-test-password")
    monkeypatch.delenv("SEED_DEV_USER_FULL_NAME", raising=False)
    return Settings(_env_file=None)


def test_seed_dev_user_is_idempotent(seed_settings: Settings) -> None:
    session = get_session_factory()()
    email = seed_settings.seed_dev_user_email
    try:
        first = seed_dev_user(session, settings=seed_settings)
        second = seed_dev_user(session, settings=seed_settings)

        assert first.created is True
        assert second.created is False
        assert first.user_id == second.user_id
        assert count_users_with_email(session, email) == 1

        user = session.scalar(select(User).where(User.email == email))
        assert user is not None
        assert verify_password(
            os.environ["SEED_DEV_USER_PASSWORD"],
            user.password_hash,
        )
    finally:
        user = session.scalar(select(User).where(User.email == email))
        if user is not None:
            session.delete(user)
            session.commit()
        session.close()