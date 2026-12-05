"""Shared login/logout helpers for HTML and JSON auth routes."""

from fastapi import Response
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.cookies import clear_auth_cookies, issue_auth_cookies
from app.schemas.auth import LoginResult
from app.services.authentication import AuthenticationService, InvalidCredentialsError


def try_login(
    response: Response,
    db: Session,
    auth: AuthenticationService,
    *,
    email: str,
    password: str,
) -> LoginResult | None:
    """Return login result and set cookies, or None when credentials are invalid."""
    try:
        result = auth.login(db, email=email, password=password)
    except InvalidCredentialsError:
        return None

    issue_auth_cookies(
        response,
        session_token=result.session_token,
        session_expires_max_age=settings.session_ttl_seconds,
    )
    return result


def try_logout(
    response: Response,
    db: Session,
    auth: AuthenticationService,
    *,
    session_token: str | None,
) -> None:
    if session_token:
        auth.logout(db, session_token=session_token)
    clear_auth_cookies(response)