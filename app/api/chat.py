"""Chat API: assembles all view context for UI routes (HTML and HTMX)."""

from app.api._fixtures import phase1 as fixture
from app.schemas.auth import AuthUser
from app.schemas.chat import ChatConversation, ChatMessage, ChatSource, ChatUser


def auth_user_to_chat_user(user: AuthUser) -> ChatUser:
    return ChatUser(
        name=user.full_name,
        email=user.email,
        role=user.role,
        department=user.department,
        initials=user.initials,
    )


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


def login_page_context(*, login_error: str | None = None) -> dict[str, object]:
    context: dict[str, object] = {"title": "Sign in"}
    if login_error:
        context["login_error"] = login_error
    return context


def chat_page_context(user: AuthUser, *, csrf_token: str) -> dict[str, object]:
    active = fixture.CONVERSATIONS[0]
    return _workspace_shell(
        user=user,
        csrf_token=csrf_token,
        page_title="Conversations",
        active_conversation=active,
        messages=active.messages,
    )


def workspace_context_for_conversation(
    user: AuthUser,
    conversation_id: str,
    *,
    csrf_token: str,
) -> dict[str, object]:
    active = get_conversation(conversation_id)
    return _workspace_shell(
        user=user,
        csrf_token=csrf_token,
        page_title=None,
        active_conversation=active,
        messages=active.messages,
    )


def workspace_context_for_new_conversation(
    user: AuthUser,
    *,
    csrf_token: str,
) -> dict[str, object]:
    active = new_conversation()
    return _workspace_shell(
        user=user,
        csrf_token=csrf_token,
        page_title=None,
        active_conversation=active,
        messages=active.messages,
    )


def assistant_message_context(
    user: AuthUser,
    user_message: str,
) -> dict[str, object] | None:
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
    return {"user": auth_user_to_chat_user(user), "message": message}


def _workspace_shell(
    *,
    user: AuthUser,
    csrf_token: str,
    page_title: str | None,
    active_conversation: ChatConversation,
    messages: tuple[ChatMessage, ...],
) -> dict[str, object]:
    context: dict[str, object] = {
        "user": auth_user_to_chat_user(user),
        "csrf_token": csrf_token,
        "active_conversation": active_conversation,
        "messages": messages,
        "conversations": list_conversations(),
        "nav_items": list_nav_items(),
    }
    if page_title is not None:
        context["title"] = page_title
    return context