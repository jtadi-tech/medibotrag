import os

os.environ.setdefault("CHAT_REPLY_DELAY_SECONDS", "0")

import pytest
from fastapi.testclient import TestClient

from app.main import create_app


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app())
