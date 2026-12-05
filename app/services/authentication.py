"""Authentication and server-side session lifecycle (no HTTP or UI)."""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import Settings, settings as default_settings
from app.core.passwords import verify_password
from app.core.session_tokens import generate_session_token, hash_session_token
from app.models.user import User
from app.models.user_session import UserSession
from app.schemas.auth import (
    AuthUser,
    LoginResult,
    SessionStatus,
    SessionValidationResult,
)


class InvalidCredentialsError(Exception):
    """Raised when email/password verification fails."""


class AuthenticationService:
    """User lookup, login, session issue/validation, and logout."""

    def __init__(self, app_settings: Settings | None = None) -> None:
        self._settings = app_settings or default_settings

    def lookup_user_by_email(self, session: Session, email: str) -> User | None:
        normalized = email.strip().lower()
        return session.scalar(select(User).where(User.email == normalized))

    def login(
        self,
        session: Session,
        *,
        email: str,
        password: str,
    ) -> LoginResult:
        """Verify credentials and create a new server-side session."""
        user = self.lookup_user_by_email(session, email)
        if user is None or not user.is_active:
            raise InvalidCredentialsError()
        if not verify_password(password, user.password_hash):
            raise InvalidCredentialsError()

        raw_token = generate_session_token()
        expires_at = datetime.now(UTC) + timedelta(
            seconds=self._settings.session_ttl_seconds,
        )
        user_session = UserSession(
            user_id=user.id,
            token_hash=hash_session_token(raw_token),
            expires_at=expires_at,
        )
        session.add(user_session)
        session.commit()
        session.refresh(user_session)

        return LoginResult(
            session_token=raw_token,
            expires_at=expires_at,
            user=self._to_auth_user(user),
        )

    def validate_session(
        self,
        session: Session,
        *,
        session_token: str,
    ) -> SessionValidationResult:
        """Classify session state: valid, missing, revoked, or expired."""
        token_hash = hash_session_token(session_token)
        user_session = session.scalar(
            select(UserSession)
            .where(UserSession.token_hash == token_hash)
            .options(joinedload(UserSession.user)),
        )
        if user_session is None:
            return SessionValidationResult(status=SessionStatus.MISSING)

        if user_session.revoked_at is not None:
            return SessionValidationResult(
                status=SessionStatus.REVOKED,
                session_id=user_session.id,
            )

        now = datetime.now(UTC)
        expires_at = user_session.expires_at
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=UTC)
        if expires_at <= now:
            return SessionValidationResult(
                status=SessionStatus.EXPIRED,
                session_id=user_session.id,
            )

        user = user_session.user
        if not user.is_active:
            return SessionValidationResult(
                status=SessionStatus.REVOKED,
                session_id=user_session.id,
            )

        return SessionValidationResult(
            status=SessionStatus.VALID,
            user=self._to_auth_user(user),
            session_id=user_session.id,
        )

    def logout(self, session: Session, *, session_token: str) -> bool:
        """Invalidate a session. Returns False when no matching session exists."""
        token_hash = hash_session_token(session_token)
        user_session = session.scalar(
            select(UserSession).where(UserSession.token_hash == token_hash),
        )
        if user_session is None:
            return False

        if user_session.revoked_at is None:
            user_session.revoked_at = datetime.now(UTC)
            session.commit()
        return True

    def invalidate_session_by_id(
        self,
        session: Session,
        *,
        session_id: uuid.UUID,
    ) -> bool:
        """Revoke a session by primary key (admin or future tooling)."""
        user_session = session.get(UserSession, session_id)
        if user_session is None:
            return False
        if user_session.revoked_at is None:
            user_session.revoked_at = datetime.now(UTC)
            session.commit()
        return True

    @staticmethod
    def _to_auth_user(user: User) -> AuthUser:
        return AuthUser(
            id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            department=user.department,
            initials=user.initials,
        )