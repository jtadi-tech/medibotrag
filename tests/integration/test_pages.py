from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import create_app


def test_root_redirects_to_login(client: TestClient) -> None:
    response = client.get("/", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "/login"


def test_login_page_renders(client: TestClient) -> None:
    response = client.get("/login")
    assert response.status_code == 200
    assert "Sign in to your workspace" in response.text
    assert 'name="email"' in response.text
    assert 'name="password"' in response.text


def test_chat_page_requires_authentication(client: TestClient) -> None:
    response = client.get("/chat", follow_redirects=False)
    assert response.status_code == 302
    assert response.headers["location"] == "/login"


def test_login_submit_redirects_to_chat(
    seeded_user_credentials: tuple[str, str],
) -> None:
    email, password = seeded_user_credentials
    client = TestClient(create_app())
    response = client.post(
        "/login",
        data={"email": email, "password": password},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/chat"


def test_login_submit_rejects_invalid_credentials(
    seeded_user_credentials: tuple[str, str],
) -> None:
    email, _password = seeded_user_credentials
    client = TestClient(create_app())
    response = client.post(
        "/login",
        data={"email": email, "password": "wrong-password"},
    )
    assert response.status_code == 401
    assert "Invalid email or password" in response.text


def test_chat_page_renders_authenticated_user(authenticated_client: TestClient) -> None:
    response = authenticated_client.get("/chat")
    assert response.status_code == 200
    assert "MediBot" in response.text
    assert "New conversation" in response.text
    assert "Conversation history" in response.text
    assert "Dr. Maya Chen" in response.text
    assert "Ask a question about authorized clinical documents" in response.text


def test_logout_clears_session(authenticated_client: TestClient) -> None:
    csrf = authenticated_client.cookies.get(settings.csrf_cookie_name)
    response = authenticated_client.post(
        "/logout",
        data={"csrf_token": csrf or ""},
        follow_redirects=False,
    )
    assert response.status_code == 303
    assert response.headers["location"] == "/login"
    chat = authenticated_client.get("/chat", follow_redirects=False)
    assert chat.status_code == 302
    assert chat.headers["location"] == "/login"


def test_static_css_is_available(client: TestClient) -> None:
    response = client.get("/static/css/app.css")
    assert response.status_code == 200
    assert "--teal" in response.text


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}