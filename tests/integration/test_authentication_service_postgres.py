"""Authentication service against PostgreSQL."""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.db.dev_seed import ensure_dev_user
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


@dataclass
class AuthTestUser:
    email: str
    password: str
    settings: Settings


@pytest.fixture
def auth_test_user() -> AuthTestUser:
    email = f"pytest-auth-{uuid.uuid4()}@test.local"
    password = "auth-integration-password"
    return AuthTestUser(
        email=email,
        password=password,
        settings=Settings(_env_file=None, session_ttl_seconds=3600),
    )


@pytest.fixture
def auth_user(auth_test_user: AuthTestUser):
    session = get_session_factory()()
    auth = AuthenticationService(auth_test_user.settings)
    ensure_dev_user(
        session,
        email=auth_test_user.email,
        password=auth_test_user.password,
        full_name="Auth Test User",
        role="doctor",
        department="Clinical",
        initials="AT",
    )
    try:
        yield session, auth, auth_test_user
    finally:
        user = session.scalar(select(User).where(User.email == auth_test_user.email))
        if user is not None:
            for row in session.scalars(
                select(UserSession).where(UserSession.user_id == user.id),
            ):
                session.delete(row)
            session.delete(user)
            session.commit()
        session.close()


def test_login_validate_logout_flow(auth_user) -> None:
    session, auth, test_user = auth_user

    login = auth.login(
        session,
        email=test_user.email,
        password=test_user.password,
    )
    assert login.user.email == test_user.email

    valid = auth.validate_session(session, session_token=login.session_token)
    assert valid.status is SessionStatus.VALID
    assert valid.user is not None
    assert valid.user.email == test_user.email

    assert auth.logout(session, session_token=login.session_token) is True
    revoked = auth.validate_session(session, session_token=login.session_token)
    assert revoked.status is SessionStatus.REVOKED


def test_login_rejects_wrong_password(auth_user) -> None:
    session, auth, test_user = auth_user
    with pytest.raises(InvalidCredentialsError):
        auth.login(session, email=test_user.email, password="wrong-password")


def test_validate_missing_token(auth_user) -> None:
    session, auth, _test_user = auth_user
    result = auth.validate_session(session, session_token="not-a-real-token")
    assert result.status is SessionStatus.MISSING


def test_validate_expired_session(auth_user) -> None:
    session, auth, test_user = auth_user
    login = auth.login(
        session,
        email=test_user.email,
        password=test_user.password,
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
    session, auth, test_user = auth_user
    user = auth.lookup_user_by_email(session, test_user.email.upper())
    assert user is not None
    assert user.email == test_user.email


def test_inactive_user_cannot_login(auth_user) -> None:
    session, auth, test_user = auth_user
    user = session.scalar(select(User).where(User.email == test_user.email))
    assert user is not None
    user.is_active = False
    session.commit()

    with pytest.raises(InvalidCredentialsError):
        auth.login(
            session,
            email=test_user.email,
            password=test_user.password,
        )