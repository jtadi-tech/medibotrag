"""Development seed against PostgreSQL."""

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.core.passwords import verify_password
from app.db.dev_seed import (
    CANONICAL_DEV_EMAILS,
    count_users_with_email,
    ensure_dev_user,
    prune_extraneous_dev_users,
    seed_dev_users,
)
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


def test_ensure_dev_user_is_idempotent() -> None:
    session = get_session_factory()()
    email = f"pytest-seed-{uuid.uuid4()}@test.local"
    password = "integration-test-password"
    try:
        first = ensure_dev_user(
            session,
            email=email,
            password=password,
            full_name="Seed Test",
            role="doctor",
            department="Clinical",
            initials="ST",
        )
        second = ensure_dev_user(
            session,
            email=email,
            password=password,
            full_name="Seed Test",
            role="doctor",
            department="Clinical",
            initials="ST",
        )

        assert first.created is True
        assert second.created is False
        assert first.user_id == second.user_id
        assert count_users_with_email(session, email) == 1

        user = session.scalar(select(User).where(User.email == email))
        assert user is not None
        assert verify_password(password, user.password_hash)
    finally:
        user = session.scalar(select(User).where(User.email == email))
        if user is not None:
            session.delete(user)
            session.commit()
        session.close()


def test_seed_dev_users_creates_canonical_role_accounts() -> None:
    session = get_session_factory()()
    password = "integration-role-seed-password"
    try:
        prune_extraneous_dev_users(session)
        results = seed_dev_users(
            session,
            settings=Settings(
                _env_file=None,
                seed_dev_user_password=password,
            ),
        )
        assert len(results) == len(CANONICAL_DEV_EMAILS)
        emails = {result.email for result in results}
        assert emails == set(CANONICAL_DEV_EMAILS)
    finally:
        session.close()