"""Chat API: assembles all view context for UI routes (HTML and HTMX)."""

from app.api._fixtures import phase1 as fixture
from app.schemas.chat import ChatConversation, ChatMessage, ChatSource, ChatUser


def current_user() -> ChatUser:
    return fixture.CURRENT_USER


def list_conversations() -> tuple[ChatConversation, ...]:
    return fixture.CONVERSATIONS


def list_nav_items() -> tuple[tuple[str, str, str], ...]:
    return fixture.NAV_ITEMS


def get_conversation(conversation_id: str) -> ChatConversation:
    for conversation in fixture.CONVERSATIONS:
        if conversation.id == conversation_id:
            return conversation
    return fixture.CONVERSATIONS[0]


def new_conversation() -> ChatConversation:
    return fixture.NEW_CONVERSATION


def login_page_context() -> dict[str, str]:
    return {"title": "Sign in"}


def chat_page_context() -> dict[str, object]:
    active = fixture.CONVERSATIONS[0]
    return _workspace_shell(
        page_title="Conversations",
        active_conversation=active,
        messages=active.messages,
    )


def workspace_context_for_conversation(conversation_id: str) -> dict[str, object]:
    active = get_conversation(conversation_id)
    return _workspace_shell(
        page_title=None,
        active_conversation=active,
        messages=active.messages,
    )


def workspace_context_for_new_conversation() -> dict[str, object]:
    active = new_conversation()
    return _workspace_shell(
        page_title=None,
        active_conversation=active,
        messages=active.messages,
    )


def assistant_message_context(user_message: str) -> dict[str, object] | None:
    content = user_message.strip()
    if not content:
        return None
    message = ChatMessage(
        role="assistant",
        content=(
            "This is a placeholder reply. Retrieval and model answers will be "
            "added in a later phase. Your question was received by the UI only."
        ),
        sources=(ChatSource("Placeholder source", "not retrieved yet"),),
    )
    return {"user": current_user(), "message": message}


def _workspace_shell(
    *,
    page_title: str | None,
    active_conversation: ChatConversation,
    messages: tuple[ChatMessage, ...],
) -> dict[str, object]:
    context: dict[str, object] = {
        "user": current_user(),
        "active_conversation": active_conversation,
        "messages": messages,
        "conversations": list_conversations(),
        "nav_items": list_nav_items(),
    }
    if page_title is not None:
        context["title"] = page_title
    return context