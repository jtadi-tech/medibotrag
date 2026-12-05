"""Admin-only access checks."""

from fastapi import Depends, HTTPException, status

from app.authorization.policy import ROLE_ADMIN
from app.dependencies.auth import get_current_user
from app.schemas.user_context import UserContext


def require_admin_user(
    user: UserContext = Depends(get_current_user),
) -> UserContext:
    if user.role != ROLE_ADMIN:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Admin access required",
        )
    return user