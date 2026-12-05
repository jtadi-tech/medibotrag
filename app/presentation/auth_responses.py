"""Unauthorized responses for HTML, HTMX, and fetch clients."""

from fastapi import Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response


def auth_required_response(request: Request) -> Response:
    """Redirect browsers; signal HTMX/fetch to go to login."""
    if request.headers.get("HX-Request"):
        return HTMLResponse(status_code=401, headers={"HX-Redirect": "/login"})
    if request.headers.get("accept", "").startswith("text/html"):
        return RedirectResponse(url="/login", status_code=302)
    return HTMLResponse(status_code=401)