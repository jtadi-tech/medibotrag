"""UserContext construction and immutability."""

import uuid

import pytest

from app.models.user import User
from app.services.user_context import user_context_from_user


def test_user_context_is_immutable() -> None:
    from app.schemas.user_context import UserContext

    context = UserContext(
        user_id=uuid.uuid4(),
        email="a@medibot.local",
        role="doctor",
        department="Clinical",
    )
    with pytest.raises(AttributeError):
        context.role = "admin"  # type: ignore[misc]


def test_user_context_from_user_row() -> None:
    user_id = uuid.uuid4()
    user = User(
        id=user_id,
        email="maya.chen@medibot.local",
        password_hash="x",
        full_name="Dr. Maya Chen",
        role="doctor",
        department="Clinical",
        initials="MC",
        is_active=True,
    )
    context = user_context_from_user(user)
    assert context.user_id == user_id
    assert context.email == "maya.chen@medibot.local"
    assert context.role == "doctor"
    assert context.department == "Clinical"