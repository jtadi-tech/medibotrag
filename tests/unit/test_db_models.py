"""ORM metadata checks (no database required)."""

from sqlalchemy import inspect

from app.db.base import Base
from app.models import User, UserSession


def test_users_and_user_sessions_registered_in_metadata() -> None:
    table_names = set(Base.metadata.tables.keys())
    assert table_names == {"users", "user_sessions"}


def test_users_table_columns() -> None:
    columns = {c.name for c in User.__table__.columns}
    assert columns == {
        "id",
        "email",
        "password_hash",
        "full_name",
        "role",
        "department",
        "initials",
        "is_active",
        "created_at",
        "updated_at",
    }


def test_user_sessions_table_columns() -> None:
    columns = {c.name for c in UserSession.__table__.columns}
    assert columns == {
        "id",
        "user_id",
        "token_hash",
        "expires_at",
        "created_at",
        "revoked_at",
    }


def test_user_sessions_foreign_key_to_users() -> None:
    fks = list(inspect(UserSession).columns["user_id"].foreign_keys)
    assert len(fks) == 1
    assert fks[0].column.table.name == "users"