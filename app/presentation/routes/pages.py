from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from app.presentation.mock import MOCK_CONVERSATIONS, MOCK_USER, NAV_ITEMS
from app.presentation.templating import templates

router = APIRouter()


@router.get("/", include_in_schema=False)
async def root() -> RedirectResponse:
    return RedirectResponse(url="/login", status_code=302)


@router.get("/login", response_class=HTMLResponse)
async def login_page(request: Request) -> HTMLResponse:
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={"title": "Sign in"},
    )


@router.post("/login", include_in_schema=False)
async def login_submit() -> RedirectResponse:
    """Phase 1 placeholder. Credential verification arrives in Phase 3."""
    return RedirectResponse(url="/chat", status_code=303)


@router.get("/chat", response_class=HTMLResponse)
async def chat_page(request: Request) -> HTMLResponse:
    active = MOCK_CONVERSATIONS[0]
    return templates.TemplateResponse(
        request=request,
        name="chat.html",
        context={
            "title": "Conversations",
            "user": MOCK_USER,
            "conversations": MOCK_CONVERSATIONS,
            "active_conversation": active,
            "messages": active.messages,
            "nav_items": NAV_ITEMS,
        },
    )


@router.get("/logout", include_in_schema=False)
async def logout() -> RedirectResponse:
    """Phase 1 placeholder. Session revocation arrives in Phase 3."""
    return RedirectResponse(url="/login", status_code=302)
