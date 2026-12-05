"""Attach session cookie reference to each request (validation stays in dependencies)."""

from collections.abc import Awaitable, Callable

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from app.core.config import settings


class SessionCookieMiddleware(BaseHTTPMiddleware):
    """Expose the raw session cookie value on request.state for downstream handlers."""

    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        request.state.session_token = request.cookies.get(settings.session_cookie_name)
        return await call_next(request)