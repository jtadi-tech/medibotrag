"""Authentication service unit tests (mocked database)."""

import uuid
from unittest.mock import MagicMock

import pytest

from app.services.authentication import AuthenticationService, InvalidCredentialsError


def test_login_rejects_unknown_user() -> None:
    session = MagicMock()
    session.scalar.return_value = None
    auth = AuthenticationService()

    with pytest.raises(InvalidCredentialsError):
        auth.login(session, email="nobody@test.local", password="secret")