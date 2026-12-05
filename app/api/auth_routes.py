"""Session cookie HTTP endpoints (UI wiring arrives in Stage 5)."""

from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response, status
from sqlalchemy.orm import Session

from app.core.auth_http import try_login, try_logout
from app.dependencies.auth import get_auth_service, get_current_user, read_session_token
from app.dependencies.csrf import verify_csrf
from app.dependencies.database import get_db
from app.schemas.user_context import UserContext
from app.services.authentication import AuthenticationService

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/login", status_code=status.HTTP_204_NO_CONTENT)
def login(
    response: Response,
    email: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
    auth: AuthenticationService = Depends(get_auth_service),
) -> Response:
    if try_login(response, db, auth, email=email, password=password) is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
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
    try_logout(response, db, auth, session_token=read_session_token(request))
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me")
def current_user(user: UserContext = Depends(get_current_user)) -> UserContext:
    """Protected route for session verification and tests."""
    return user