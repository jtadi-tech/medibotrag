import os
import uuid

os.environ.setdefault("CHAT_REPLY_DELAY_SECONDS", "0")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.db.dev_seed import ensure_dev_user
from app.db.session import get_engine, get_session_factory
from app.main import create_app


def postgres_available() -> bool:
    try:
        from sqlalchemy import text

        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except OperationalError:
        return False


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())


@pytest.fixture
def seeded_user_credentials() -> tuple[str, str]:
    if not postgres_available():
        pytest.skip("PostgreSQL not available")
    email = f"pytest-ui-{uuid.uuid4()}@test.local"
    password = "ui-test-password"
    session = get_session_factory()()
    ensure_dev_user(
        session,
        email=email,
        password=password,
        full_name="UI Test User",
        role="doctor",
        department="Clinical",
        initials="UI",
    )
    session.close()
    return email, password


@pytest.fixture
def authenticated_client(seeded_user_credentials: tuple[str, str]) -> TestClient:
    email, password = seeded_user_credentials
    client = TestClient(create_app())
    response = client.post(
        "/login",
        data={"email": email, "password": password},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/chat"
    return client