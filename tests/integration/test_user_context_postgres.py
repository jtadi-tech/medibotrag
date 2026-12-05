"""UserContext resolution integrated with sessions and PostgreSQL."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from app.core.config import Settings, settings
from app.db.dev_seed import ensure_dev_user
from app.db.session import get_engine, get_session_factory
from app.main import create_app
from app.models.user import User
from app.models.user_session import UserSession
from app.services.authentication import AuthenticationService
from app.services.user_context import resolve_user_context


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
        reason="PostgreSQL not available",
    ),
]


@pytest.fixture
def auth_bundle():
    email = f"pytest-uctx-{uuid.uuid4()}@test.local"
    password = "uctx-test-password"
    settings = Settings(_env_file=None)

    session = get_session_factory()()
    ensure_dev_user(
        session,
        email=email,
        password=password,
        full_name="User Context Test",
        role="doctor",
        department="Clinical",
        initials="UC",
    )
    auth = AuthenticationService(settings)
    login = auth.login(session, email=email, password=password)
    session.close()
    try:
        yield auth, email, login.session_token, settings
    finally:
        cleanup = get_session_factory()()
        user = cleanup.scalar(select(User).where(User.email == email))
        if user is not None:
            for row in cleanup.scalars(
                select(UserSession).where(UserSession.user_id == user.id),
            ):
                cleanup.delete(row)
            cleanup.delete(user)
            cleanup.commit()
        cleanup.close()


def test_valid_session_produces_user_context(auth_bundle) -> None:
    auth, email, token, _settings = auth_bundle
    with get_session_factory()() as db:
        context = resolve_user_context(db, auth, session_token=token)
        assert context is not None
        assert context.email == email
        assert context.role == "doctor"
        assert context.department == "Clinical"


def test_missing_session_returns_none(auth_bundle) -> None:
    auth, _email, _token, _settings = auth_bundle
    with get_session_factory()() as db:
        assert resolve_user_context(db, auth, session_token=None) is None


def test_expired_session_returns_none(auth_bundle) -> None:
    auth, email, token, _settings = auth_bundle
    db = get_session_factory()()
    try:
        user = db.scalar(select(User).where(User.email == email))
        assert user is not None
        row = db.scalar(select(UserSession).where(UserSession.user_id == user.id))
        assert row is not None
        row.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        db.commit()
        assert resolve_user_context(db, auth, session_token=token) is None
    finally:
        db.close()


def test_revoked_session_returns_none(auth_bundle) -> None:
    auth, _email, token, _settings = auth_bundle
    with get_session_factory()() as db:
        auth.logout(db, session_token=token)
        assert resolve_user_context(db, auth, session_token=token) is None


def test_inactive_account_returns_none(auth_bundle) -> None:
    auth, email, token, _settings = auth_bundle
    db = get_session_factory()()
    try:
        user = db.scalar(select(User).where(User.email == email))
        assert user is not None
        user.is_active = False
        db.commit()
        assert resolve_user_context(db, auth, session_token=token) is None
    finally:
        db.close()


def test_role_change_visible_on_next_resolution(auth_bundle) -> None:
    auth, email, token, _settings = auth_bundle
    db = get_session_factory()()
    try:
        before = resolve_user_context(db, auth, session_token=token)
        assert before is not None
        assert before.role == "doctor"

        user = db.scalar(select(User).where(User.email == email))
        assert user is not None
        user.role = "nurse"
        user.department = "Clinical"
        db.commit()

        after = resolve_user_context(db, auth, session_token=token)
        assert after is not None
        assert after.role == "nurse"
    finally:
        db.close()


def test_api_me_returns_user_context(auth_bundle) -> None:
    _auth, email, token, _settings = auth_bundle
    client = TestClient(create_app())
    client.cookies.set(settings.session_cookie_name, token)
    response = client.get("/api/auth/me")
    assert response.status_code == 200
    payload = response.json()
    assert payload["email"] == email
    assert payload["role"] == "doctor"
    assert "user_id" in payload