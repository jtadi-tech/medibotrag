import asyncio

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse

from app.api import chat as chat_api
from app.core.config import settings
from app.presentation.templating import templates

router = APIRouter(prefix="/htmx", include_in_schema=False)


@router.get("/conversations/{conversation_id}", response_class=HTMLResponse)
async def load_conversation(request: Request, conversation_id: str) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="partials/workspace.html",
        context=chat_api.workspace_context_for_conversation(conversation_id),
    )


@router.post("/conversations", response_class=HTMLResponse)
async def new_conversation(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="partials/workspace.html",
        context=chat_api.workspace_context_for_new_conversation(),
    )


@router.post("/messages", response_class=HTMLResponse)
async def send_message(request: Request, message: str = Form(...)) -> HTMLResponse:
    if settings.chat_reply_delay_seconds > 0:
        await asyncio.sleep(settings.chat_reply_delay_seconds)
    context = chat_api.assistant_message_context(message)
    if context is None:
        return HTMLResponse(content="", status_code=200)
    return templates.TemplateResponse(
        request=request,
        name="partials/message.html",
        context=context,
    )