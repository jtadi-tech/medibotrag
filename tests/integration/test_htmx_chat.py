from fastapi.testclient import TestClient


def test_send_message_returns_assistant_only(client: TestClient) -> None:
    response = client.post("/htmx/messages", data={"message": "What is the protocol?"})
    assert response.status_code == 200
    assert "What is the protocol?" not in response.text
    assert "message-assistant" in response.text
    assert "placeholder reply" in response.text
    assert "Placeholder source" in response.text


def test_blank_message_returns_empty_body(client: TestClient) -> None:
    response = client.post("/htmx/messages", data={"message": "   "})
    assert response.status_code == 200
    assert response.text == ""


def test_load_conversation_partial(client: TestClient) -> None:
    response = client.get("/htmx/conversations/conv-mri")
    assert response.status_code == 200
    assert "MRI contrast guidance" in response.text
    assert "gadolinium" in response.text


def test_new_conversation_empty_workspace(client: TestClient) -> None:
    response = client.post("/htmx/conversations")
    assert response.status_code == 200
    assert "New conversation" in response.text
    assert "Ask about authorized documents" in response.text
