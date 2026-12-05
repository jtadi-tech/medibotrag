"""Auth API cookie, CSRF, and protected route tests."""

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import select
from sqlalchemy.exc import OperationalError

from app.core.config import settings
from app.core.config import Settings
from app.db.dev_seed import seed_dev_user
from app.db.session import get_engine, get_session_factory
from app.main import create_app
from app.models.user import User
from app.models.user_session import UserSession
from fastapi.testclient import TestClient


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
def api_client(monkeypatch: pytest.MonkeyPatch):
    email = f"pytest-api-{uuid.uuid4()}@test.local"
    password = "api-integration-password"
    monkeypatch.setenv("SEED_DEV_USER_EMAIL", email)
    monkeypatch.setenv("SEED_DEV_USER_PASSWORD", password)

    session = get_session_factory()()
    seed_dev_user(session, settings=Settings(_env_file=None))
    session.close()

    client = TestClient(create_app())
    yield client, email, password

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


def _login(client: TestClient, email: str, password: str):
    return client.post(
        "/api/auth/login",
        data={"email": email, "password": password},
    )


def test_login_sets_cookies_and_me_returns_user(api_client) -> None:
    client, email, password = api_client
    login_response = _login(client, email, password)
    assert login_response.status_code == 204
    assert settings.session_cookie_name in login_response.cookies
    assert settings.csrf_cookie_name in login_response.cookies

    me_response = client.get("/api/auth/me")
    assert me_response.status_code == 200
    payload = me_response.json()
    assert payload["email"] == email


def test_me_without_session_returns_401(api_client) -> None:
    client, _email, _password = api_client
    response = client.get("/api/auth/me")
    assert response.status_code == 401


def test_me_with_invalid_session_cookie_returns_401(api_client) -> None:
    client, _email, _password = api_client
    client.cookies.set(settings.session_cookie_name, "not-valid")
    response = client.get("/api/auth/me")
    assert response.status_code == 401


def test_me_with_expired_session_returns_401(api_client) -> None:
    client, email, password = api_client
    login_response = _login(client, email, password)
    assert login_response.status_code == 204

    db = get_session_factory()()
    try:
        user = db.scalar(select(User).where(User.email == email))
        assert user is not None
        user_session = db.scalar(
            select(UserSession).where(UserSession.user_id == user.id),
        )
        assert user_session is not None
        user_session.expires_at = datetime.now(UTC) - timedelta(seconds=1)
        db.commit()
    finally:
        db.close()

    response = client.get("/api/auth/me")
    assert response.status_code == 401


def test_logout_clears_session_and_requires_csrf(api_client) -> None:
    client, email, password = api_client
    login_response = _login(client, email, password)
    csrf_token = login_response.cookies.get(settings.csrf_cookie_name)

    missing_csrf = client.post("/api/auth/logout")
    assert missing_csrf.status_code == 403

    logout_response = client.post(
        "/api/auth/logout",
        headers={"X-CSRF-Token": csrf_token or ""},
    )
    assert logout_response.status_code == 204

    me_response = client.get("/api/auth/me")
    assert me_response.status_code == 401


def test_login_rejects_bad_password(api_client) -> None:
    client, email, _password = api_client
    response = _login(client, email, "wrong-password")
    assert response.status_code == 401