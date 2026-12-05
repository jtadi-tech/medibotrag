"""Session cookie HTTP endpoints (UI wiring arrives in Stage 5)."""

from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.cookies import clear_auth_cookies, issue_auth_cookies
from app.dependencies.auth import get_auth_service, read_session_token, require_authenticated_user
from app.dependencies.csrf import verify_csrf
from app.dependencies.database import get_db
from app.schemas.auth import AuthUser
from app.services.authentication import AuthenticationService, InvalidCredentialsError

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", status_code=status.HTTP_204_NO_CONTENT)
def login(
    response: Response,
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
    auth: AuthenticationService = Depends(get_auth_service),
) -> Response:
    try:
        result = auth.login(db, email=email, password=password)
    except InvalidCredentialsError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        ) from exc

    issue_auth_cookies(
        response,
        session_token=result.session_token,
        session_expires_max_age=settings.session_ttl_seconds,
    )
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, dependencies=[Depends(verify_csrf)])
def logout(
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    auth: AuthenticationService = Depends(get_auth_service),
) -> Response:
    token = read_session_token(request)
    if token:
        auth.logout(db, session_token=token)
    clear_auth_cookies(response)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me")
def current_user(user: AuthUser = Depends(require_authenticated_user)) -> AuthUser:
    """Protected route for session verification and tests."""
    return user