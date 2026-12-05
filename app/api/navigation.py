"""Sidebar navigation assembled per authenticated user."""

from app.api._fixtures import phase1 as fixture
from app.authorization.policy import ROLE_ADMIN
from app.schemas.user_context import UserContext


def list_nav_items_for_user(user_context: UserContext) -> tuple[tuple[str, str, str, str], ...]:
    items: list[tuple[str, str, str, str]] = [
        (icon, label, href, state) for icon, label, href, state in fixture.NAV_ITEMS
    ]
    if user_context.role == ROLE_ADMIN:
        items.append(("shield", "Admin", "/admin", ""))
    return tuple(items)