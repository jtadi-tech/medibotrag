"""CSRF behavior on auth API routes."""

from fastapi.testclient import TestClient

from app.main import create_app


def test_logout_requires_csrf() -> None:
    client = TestClient(create_app())
    response = client.post("/api/auth/logout")
    assert response.status_code == 403