from fastapi.testclient import TestClient

from app.core.config import settings


def _csrf_headers(client: TestClient) -> dict[str, str]:
    token = client.cookies.get(settings.csrf_cookie_name)
    return {"X-CSRF-Token": token or ""}


def test_htmx_endpoints_require_authentication(client: TestClient) -> None:
    response = client.get("/htmx/conversations/conv-mri")
    assert response.status_code == 401


def test_send_message_returns_assistant_only(authenticated_client: TestClient) -> None:
    response = authenticated_client.post(
        "/htmx/messages",
        data={"message": "What is the protocol?"},
        headers=_csrf_headers(authenticated_client),
    )
    assert response.status_code == 200
    assert "What is the protocol?" not in response.text
    assert "message-assistant" in response.text
    lowered = response.text.lower()
    assert (
        "indexed documents" in lowered
        or "allowed to access" in lowered
        or "temporarily unavailable" in lowered
        or "no relevant content" in lowered
        or "sources" in lowered
        or "retrieved matching" in lowered
        or "could not reach the local llm" in lowered
    )


def test_blank_message_returns_empty_body(authenticated_client: TestClient) -> None:
    response = authenticated_client.post(
        "/htmx/messages",
        data={"message": "   "},
        headers=_csrf_headers(authenticated_client),
    )
    assert response.status_code == 200
    assert response.text == ""


def test_send_message_rejects_missing_csrf(authenticated_client: TestClient) -> None:
    response = authenticated_client.post(
        "/htmx/messages",
        data={"message": "What is the protocol?"},
    )
    assert response.status_code == 403


def test_load_conversation_partial(authenticated_client: TestClient) -> None:
    response = authenticated_client.get("/htmx/conversations/conv-mri")
    assert response.status_code == 200
    assert "MRI contrast guidance" in response.text
    assert "gadolinium" in response.text


def test_new_conversation_empty_workspace(authenticated_client: TestClient) -> None:
    response = authenticated_client.post(
        "/htmx/conversations",
        headers=_csrf_headers(authenticated_client),
    )
    assert response.status_code == 200
    assert "New conversation" in response.text
    assert "Ask about authorized documents" in response.text