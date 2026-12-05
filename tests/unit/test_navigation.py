"""Role-aware navigation."""

from app.api.navigation import list_nav_items_for_user
from app.authorization.policy import ROLE_ADMIN
from app.schemas.user_context import UserContext
import uuid


def _context(role: str) -> UserContext:
    return UserContext(
        user_id=uuid.uuid4(),
        email="u@test.local",
        role=role,
        department="Clinical",
    )


def test_admin_nav_includes_admin_link() -> None:
    items = list_nav_items_for_user(_context(ROLE_ADMIN))
    assert any(label == "Admin" and href == "/admin" for _i, label, href, _s in items)


def test_doctor_nav_omits_admin_link() -> None:
    items = list_nav_items_for_user(_context("doctor"))
    assert not any(label == "Admin" for _i, label, _href, _s in items)