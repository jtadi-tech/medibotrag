from fastapi import APIRouter, Depends, Form, Request, Response
from fastapi.responses import HTMLResponse, RedirectResponse
from sqlalchemy.orm import Session

from app.api import chat as chat_api
from app.core.auth_http import try_login, try_logout
from app.core.config import settings
from app.dependencies.auth import get_auth_service, read_session_token, try_get_current_user
from app.dependencies.csrf import verify_csrf_form
from app.dependencies.database import get_db
from app.presentation.templating import templates
from app.services.authentication import AuthenticationService

router = APIRouter()


@router.get("/", include_in_schema=False)
async def root() -> RedirectResponse:
    return RedirectResponse(url="/login", status_code=302)


@router.get("/login", response_class=HTMLResponse)
async def login_page(
    request: Request,
    db: Session = Depends(get_db),
    auth: AuthenticationService = Depends(get_auth_service),
) -> Response:
    if try_get_current_user(request, db, auth) is not None:
        return RedirectResponse(url="/chat", status_code=302)
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context=chat_api.login_page_context(),
    )


@router.post("/login", include_in_schema=False)
async def login_submit(
    request: Request,
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
    auth: AuthenticationService = Depends(get_auth_service),
) -> Response:
    response = RedirectResponse(url="/chat", status_code=303)
    if try_login(response, db, auth, email=email, password=password) is None:
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context=chat_api.login_page_context(
                login_error="Invalid email or password.",
            ),
            status_code=401,
        )
    return response


@router.get("/chat", response_class=HTMLResponse)
async def chat_page(
    request: Request,
    db: Session = Depends(get_db),
    auth: AuthenticationService = Depends(get_auth_service),
) -> Response:
    user_context = try_get_current_user(request, db, auth)
    if user_context is None:
        return RedirectResponse(url="/login", status_code=302)
    return templates.TemplateResponse(
        request=request,
        name="chat.html",
        context=chat_api.chat_page_context(
            db,
            user_context,
            csrf_token=request.cookies.get(settings.csrf_cookie_name, ""),
        ),
    )


@router.post("/logout", include_in_schema=False)
async def logout(
    request: Request,
    csrf_token: str = Form(...),
    db: Session = Depends(get_db),
    auth: AuthenticationService = Depends(get_auth_service),
) -> Response:
    verify_csrf_form(request, csrf_token)
    response = RedirectResponse(url="/login", status_code=303)
    try_logout(response, db, auth, session_token=read_session_token(request))
    return response