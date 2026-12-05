from fastapi.testclient import TestClient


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


def test_login_submit_redirects_to_chat(client: TestClient) -> None:
    response = client.post("/login", follow_redirects=False)
    assert response.status_code == 303
    assert response.headers["location"] == "/chat"


def test_chat_page_renders_layout(client: TestClient) -> None:
    response = client.get("/chat")
    assert response.status_code == 200
    assert "MediBot" in response.text
    assert "New conversation" in response.text
    assert "Conversation history" in response.text
    assert "Dr. Maya Chen" in response.text
    assert "Ask a question about authorized clinical documents" in response.text


def test_static_css_is_available(client: TestClient) -> None:
    response = client.get("/static/css/app.css")
    assert response.status_code == 200
    assert "--teal" in response.text


def test_health(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
