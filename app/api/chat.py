"""Chat API: assembles all view context for UI routes (HTML and HTMX)."""

from sqlalchemy.orm import Session

from app.api._fixtures import phase1 as fixture
from app.api.navigation import list_nav_items_for_user
from app.models.user import User
from app.schemas.chat import ChatConversation, ChatMessage, ChatSource, ChatUser
from app.schemas.user_context import UserContext
from app.core.config import settings
from app.services.llm_generation import format_answer_for_chat
from app.services.retrieval import retrieve_chunks_for_user


def chat_user_from_context(db: Session, context: UserContext) -> ChatUser:
    """Resolve display fields from PostgreSQL; identity and RBAC use UserContext."""
    user = db.get(User, context.user_id)
    if user is None:
        raise LookupError("Authenticated user record not found")
    return ChatUser(
        name=user.full_name,
        email=context.email,
        role=context.role,
        department=context.department,
        initials=user.initials,
    )


def list_conversations() -> tuple[ChatConversation, ...]:
    return fixture.CONVERSATIONS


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


def chat_page_context(
    db: Session,
    context: UserContext,
    *,
    csrf_token: str,
) -> dict[str, object]:
    active = fixture.CONVERSATIONS[0]
    return _workspace_shell(
        db=db,
        user_context=context,
        csrf_token=csrf_token,
        page_title="Conversations",
        active_conversation=active,
        messages=active.messages,
    )


def workspace_context_for_conversation(
    db: Session,
    context: UserContext,
    conversation_id: str,
    *,
    csrf_token: str,
) -> dict[str, object]:
    active = get_conversation(conversation_id)
    return _workspace_shell(
        db=db,
        user_context=context,
        csrf_token=csrf_token,
        page_title=None,
        active_conversation=active,
        messages=active.messages,
    )


def workspace_context_for_new_conversation(
    db: Session,
    context: UserContext,
    *,
    csrf_token: str,
) -> dict[str, object]:
    active = new_conversation()
    return _workspace_shell(
        db=db,
        user_context=context,
        csrf_token=csrf_token,
        page_title=None,
        active_conversation=active,
        messages=active.messages,
    )


def assistant_message_context(
    db: Session,
    context: UserContext,
    user_message: str,
) -> dict[str, object] | None:
    content = user_message.strip()
    if not content:
        return None

    retrieval = retrieve_chunks_for_user(db, user=context, query=content)
    response = retrieval.response
    sources = tuple(
        ChatSource(
            chunk.document_title,
            f"{chunk.access_classification} · chunk {chunk.chunk_index}",
        )
        for chunk in response.chunks
    )
    message = ChatMessage(
        role="assistant",
        content=format_answer_for_chat(response, app_settings=settings),
        sources=sources,
    )
    return {
        "user": chat_user_from_context(db, context),
        "message": message,
    }


def _workspace_shell(
    *,
    db: Session,
    user_context: UserContext,
    csrf_token: str,
    page_title: str | None,
    active_conversation: ChatConversation,
    messages: tuple[ChatMessage, ...],
) -> dict[str, object]:
    shell: dict[str, object] = {
        "user": chat_user_from_context(db, user_context),
        "csrf_token": csrf_token,
        "active_conversation": active_conversation,
        "messages": messages,
        "conversations": list_conversations(),
        "nav_items": list_nav_items_for_user(user_context),
    }
    if page_title is not None:
        shell["title"] = page_title
    return shell