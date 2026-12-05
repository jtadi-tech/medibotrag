from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse

from app.presentation.mock import (
    MOCK_CONVERSATIONS,
    MOCK_USER,
    MockConversation,
    MockSource,
    NEW_CONVERSATION,
)
from app.presentation.templating import templates

router = APIRouter(prefix="/htmx", include_in_schema=False)


def _conversation_by_id(conversation_id: str) -> MockConversation:
    for conversation in MOCK_CONVERSATIONS:
        if conversation.id == conversation_id:
            return conversation
    return MOCK_CONVERSATIONS[0]


@router.get("/conversations/{conversation_id}", response_class=HTMLResponse)
async def load_conversation(request: Request, conversation_id: str) -> HTMLResponse:
    conversation = _conversation_by_id(conversation_id)
    return templates.TemplateResponse(
        request=request,
        name="partials/workspace.html",
        context={
            "user": MOCK_USER,
            "active_conversation": conversation,
            "messages": conversation.messages,
            "conversations": MOCK_CONVERSATIONS,
        },
    )


@router.post("/conversations", response_class=HTMLResponse)
async def new_conversation(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="partials/workspace.html",
        context={
            "user": MOCK_USER,
            "active_conversation": NEW_CONVERSATION,
            "messages": NEW_CONVERSATION.messages,
            "conversations": MOCK_CONVERSATIONS,
        },
    )


@router.post("/messages", response_class=HTMLResponse)
async def send_message(request: Request, message: str = Form(...)) -> HTMLResponse:
    content = message.strip()
    if not content:
        return HTMLResponse(content="", status_code=200)
    return templates.TemplateResponse(
        request=request,
        name="partials/message_pair.html",
        context={
            "user_message": content,
            "assistant_message": (
                "This is a placeholder reply. Retrieval and model answers will be "
                "added in a later phase. Your question was received by the UI only."
            ),
            "sources": (
                MockSource("Placeholder source", "not retrieved yet"),
            ),
        },
    )
