"""Session and CSRF cookie configuration for responses."""

import secrets
from typing import Literal

from fastapi import Response

from app.core.config import Settings, settings as default_settings


def issue_auth_cookies(
    response: Response,
    *,
    session_token: str,
    session_expires_max_age: int,
    app_settings: Settings | None = None,
) -> str:
    """
    Attach HttpOnly session cookie and readable CSRF cookie.

    Returns the CSRF token so callers can embed it in HTML in a later UI phase.
    """
    cfg = app_settings or default_settings
    csrf_token = secrets.token_urlsafe(32)
    _set_cookie(
        response,
        name=cfg.session_cookie_name,
        value=session_token,
        max_age=session_expires_max_age,
        httponly=True,
        secure=cfg.session_cookie_secure,
        samesite=cfg.session_cookie_samesite,
    )
    _set_cookie(
        response,
        name=cfg.csrf_cookie_name,
        value=csrf_token,
        max_age=session_expires_max_age,
        httponly=False,
        secure=cfg.session_cookie_secure,
        samesite=cfg.session_cookie_samesite,
    )
    return csrf_token


def clear_auth_cookies(
    response: Response,
    *,
    app_settings: Settings | None = None,
) -> None:
    cfg = app_settings or default_settings
    response.delete_cookie(
        key=cfg.session_cookie_name,
        path="/",
        secure=cfg.session_cookie_secure,
        httponly=True,
        samesite=cfg.session_cookie_samesite,
    )
    response.delete_cookie(
        key=cfg.csrf_cookie_name,
        path="/",
        secure=cfg.session_cookie_secure,
        httponly=False,
        samesite=cfg.session_cookie_samesite,
    )


def _set_cookie(
    response: Response,
    *,
    name: str,
    value: str,
    max_age: int,
    httponly: bool,
    secure: bool,
    samesite: Literal["lax", "strict", "none"],
) -> None:
    response.set_cookie(
        key=name,
        value=value,
        max_age=max_age,
        path="/",
        httponly=httponly,
        secure=secure,
        samesite=samesite,
    )