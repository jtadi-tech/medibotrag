"""Authentication service against PostgreSQL."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.db.dev_seed import seed_dev_user
from app.db.session import get_engine, get_session_factory
from app.models.user import User
from app.models.user_session import UserSession
from app.schemas.auth import SessionStatus
from app.services.authentication import AuthenticationService, InvalidCredentialsError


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
def auth_settings(monkeypatch: pytest.MonkeyPatch) -> Settings:
    email = f"pytest-auth-{uuid.uuid4()}@test.local"
    password = "auth-integration-password"
    monkeypatch.setenv("SEED_DEV_USER_EMAIL", email)
    monkeypatch.setenv("SEED_DEV_USER_PASSWORD", password)
    monkeypatch.setenv("SESSION_TTL_SECONDS", "3600")
    return Settings(_env_file=None)


@pytest.fixture
def auth_user(auth_settings: Settings):
    session = get_session_factory()()
    auth = AuthenticationService(auth_settings)
    seed_dev_user(session, settings=auth_settings)
    try:
        yield session, auth, auth_settings
    finally:
        email = auth_settings.seed_dev_user_email
        user = session.scalar(select(User).where(User.email == email))
        if user is not None:
            for row in session.scalars(
                select(UserSession).where(UserSession.user_id == user.id),
            ):
                session.delete(row)
            session.delete(user)
            session.commit()
        session.close()


def test_login_validate_logout_flow(auth_user) -> None:
    session, auth, settings = auth_user
    password = settings.seed_dev_user_password

    login = auth.login(
        session,
        email=settings.seed_dev_user_email,
        password=password,
    )
    assert login.user.email == settings.seed_dev_user_email

    valid = auth.validate_session(session, session_token=login.session_token)
    assert valid.status is SessionStatus.VALID
    assert valid.user is not None
    assert valid.user.email == settings.seed_dev_user_email

    assert auth.logout(session, session_token=login.session_token) is True
    revoked = auth.validate_session(session, session_token=login.session_token)
    assert revoked.status is SessionStatus.REVOKED


def test_login_rejects_wrong_password(auth_user) -> None:
    session, auth, settings = auth_user
    with pytest.raises(InvalidCredentialsError):
        auth.login(session, email=settings.seed_dev_user_email, password="wrong-password")


def test_validate_missing_token(auth_user) -> None:
    session, auth, _settings = auth_user
    result = auth.validate_session(session, session_token="not-a-real-token")
    assert result.status is SessionStatus.MISSING


def test_validate_expired_session(auth_user) -> None:
    session, auth, settings = auth_user
    login = auth.login(
        session,
        email=settings.seed_dev_user_email,
        password=settings.seed_dev_user_password,
    )
    user_session = session.scalar(
        select(UserSession).where(
            UserSession.user_id == login.user.id,
        ),
    )
    assert user_session is not None
    user_session.expires_at = datetime.now(UTC) - timedelta(seconds=1)
    session.commit()

    result = auth.validate_session(session, session_token=login.session_token)
    assert result.status is SessionStatus.EXPIRED


def test_lookup_user_by_email(auth_user) -> None:
    session, auth, settings = auth_user
    user = auth.lookup_user_by_email(session, settings.seed_dev_user_email.upper())
    assert user is not None
    assert user.email == settings.seed_dev_user_email


def test_inactive_user_cannot_login(auth_user, auth_settings: Settings) -> None:
    session, auth, settings = auth_user
    user = session.scalar(select(User).where(User.email == settings.seed_dev_user_email))
    assert user is not None
    user.is_active = False
    session.commit()

    with pytest.raises(InvalidCredentialsError):
        auth.login(
            session,
            email=settings.seed_dev_user_email,
            password=settings.seed_dev_user_password,
        )