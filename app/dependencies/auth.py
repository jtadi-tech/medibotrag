"""Authentication dependencies and UserContext resolution."""

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.dependencies.database import get_db
from app.schemas.user_context import UserContext
from app.services.authentication import AuthenticationService
from app.services.user_context import resolve_user_context


def get_auth_service() -> AuthenticationService:
    return AuthenticationService(settings)


def read_session_token(request: Request) -> str | None:
    return request.cookies.get(settings.session_cookie_name)


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
    auth: AuthenticationService = Depends(get_auth_service),
) -> UserContext:
    """Require a valid session and return an immutable UserContext."""
    context = resolve_user_context(
        db,
        auth,
        session_token=read_session_token(request),
    )
    if context is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )
    return context


def try_get_current_user(
    request: Request,
    db: Session = Depends(get_db),
    auth: AuthenticationService = Depends(get_auth_service),
) -> UserContext | None:
    """Return UserContext when the session is valid; otherwise None."""
    return resolve_user_context(
        db,
        auth,
        session_token=read_session_token(request),
    )