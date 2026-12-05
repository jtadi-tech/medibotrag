"""Authentication dependencies and optional session middleware state."""

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.dependencies.database import get_db
from app.schemas.auth import AuthUser, SessionStatus
from app.services.authentication import AuthenticationService


def get_auth_service() -> AuthenticationService:
    return AuthenticationService(settings)


def read_session_token(request: Request) -> str | None:
    return request.cookies.get(settings.session_cookie_name)


def resolve_authenticated_user(
    request: Request,
    db: Session,
    auth: AuthenticationService,
) -> AuthUser | None:
    token = read_session_token(request)
    if not token:
        return None

    result = auth.validate_session(db, session_token=token)
    if result.status is not SessionStatus.VALID or result.user is None:
        return None
    return result.user


def require_authenticated_user(
    request: Request,
    db: Session = Depends(get_db),
    auth: AuthenticationService = Depends(get_auth_service),
) -> AuthUser:
    token = read_session_token(request)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )

    result = auth.validate_session(db, session_token=token)
    if result.status is not SessionStatus.VALID or result.user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
        )
    return result.user