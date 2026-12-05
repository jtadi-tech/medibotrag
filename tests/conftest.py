import os
import uuid

os.environ.setdefault("CHAT_REPLY_DELAY_SECONDS", "0")

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.db.dev_seed import seed_dev_user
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
def seeded_user_credentials(monkeypatch: pytest.MonkeyPatch) -> tuple[str, str]:
    if not postgres_available():
        pytest.skip("PostgreSQL not available")
    email = f"pytest-ui-{uuid.uuid4()}@test.local"
    password = "ui-test-password"
    monkeypatch.setenv("SEED_DEV_USER_EMAIL", email)
    monkeypatch.setenv("SEED_DEV_USER_PASSWORD", password)

    session = get_session_factory()()
    seed_dev_user(session, settings=Settings(_env_file=None))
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