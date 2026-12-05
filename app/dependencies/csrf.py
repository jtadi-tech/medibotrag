"""CSRF validation for cookie-authenticated state-changing requests."""

from fastapi import HTTPException, Request, status

from app.core.config import settings


def verify_csrf(request: Request) -> None:
    """
    Double-submit check: X-CSRF-Token header must match the CSRF cookie.

    Intended for POST/PUT/PATCH/DELETE on session-authenticated routes.
    """
    header_token = request.headers.get("X-CSRF-Token")
    cookie_token = request.cookies.get(settings.csrf_cookie_name)
    if not header_token or not cookie_token or header_token != cookie_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="CSRF validation failed",
        )