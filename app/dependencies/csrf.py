"""CSRF validation for cookie-authenticated state-changing requests."""

import secrets

from fastapi import HTTPException, Request, status

from app.core.config import settings


def csrf_tokens_match(request: Request, submitted: str | None) -> bool:
    cookie_token = request.cookies.get(settings.csrf_cookie_name)
    if not submitted or not cookie_token:
        return False
    return secrets.compare_digest(submitted, cookie_token)


def verify_csrf(request: Request) -> None:
    """
    Double-submit check: X-CSRF-Token header must match the CSRF cookie.

    Intended for POST/PUT/PATCH/DELETE on session-authenticated routes.
    """
    header_token = request.headers.get("X-CSRF-Token")
    if csrf_tokens_match(request, header_token):
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="CSRF validation failed",
    )


def verify_csrf_form(request: Request, csrf_token: str) -> None:
    """Validate CSRF token supplied as a form field (e.g. logout)."""
    if csrf_tokens_match(request, csrf_token):
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="CSRF validation failed",
    )