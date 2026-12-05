import asyncio

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import HTMLResponse, Response
from sqlalchemy.orm import Session

from app.api import chat as chat_api
from app.core.config import settings
from app.dependencies.auth import get_auth_service, try_get_current_user
from app.dependencies.csrf import verify_csrf
from app.dependencies.database import get_db
from app.presentation.auth_responses import auth_required_response
from app.presentation.templating import templates
from app.services.authentication import AuthenticationService

router = APIRouter(prefix="/htmx", include_in_schema=False)


@router.get("/conversations/{conversation_id}", response_class=HTMLResponse)
async def load_conversation(
    request: Request,
    conversation_id: str,
    db: Session = Depends(get_db),
    auth: AuthenticationService = Depends(get_auth_service),
) -> Response:
    user_context = try_get_current_user(request, db, auth)
    if user_context is None:
        return auth_required_response(request)
    return templates.TemplateResponse(
        request=request,
        name="partials/workspace.html",
        context=chat_api.workspace_context_for_conversation(
            db,
            user_context,
            conversation_id,
            csrf_token=request.cookies.get(settings.csrf_cookie_name, ""),
        ),
    )


@router.post("/conversations", dependencies=[Depends(verify_csrf)], response_class=HTMLResponse)
async def new_conversation(
    request: Request,
    db: Session = Depends(get_db),
    auth: AuthenticationService = Depends(get_auth_service),
) -> Response:
    user_context = try_get_current_user(request, db, auth)
    if user_context is None:
        return auth_required_response(request)
    return templates.TemplateResponse(
        request=request,
        name="partials/workspace.html",
        context=chat_api.workspace_context_for_new_conversation(
            db,
            user_context,
            csrf_token=request.cookies.get(settings.csrf_cookie_name, ""),
        ),
    )


@router.post("/messages", dependencies=[Depends(verify_csrf)], response_class=HTMLResponse)
async def send_message(
    request: Request,
    message: str = Form(...),
    db: Session = Depends(get_db),
    auth: AuthenticationService = Depends(get_auth_service),
) -> Response:
    user_context = try_get_current_user(request, db, auth)
    if user_context is None:
        return auth_required_response(request)

    if settings.chat_reply_delay_seconds > 0:
        await asyncio.sleep(settings.chat_reply_delay_seconds)
    context = chat_api.assistant_message_context(db, user_context, message)
    if context is None:
        return HTMLResponse(content="", status_code=200)
    return templates.TemplateResponse(
        request=request,
        name="partials/message.html",
        context=context,
    )