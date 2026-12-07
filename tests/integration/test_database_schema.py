"""PostgreSQL schema verification (skipped when DATABASE_URL is unreachable)."""

import os

import pytest
from sqlalchemy import inspect, text
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.db.session import get_engine


def _database_available() -> bool:
    url = os.environ.get("DATABASE_URL") or Settings().database_url
    engine = get_engine()
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except OperationalError:
        return False


pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(
        not _database_available(),
        reason="PostgreSQL not available (set DATABASE_URL and run migrations)",
    ),
]


def test_migrated_tables_exist() -> None:
    engine = get_engine()
    inspector = inspect(engine)
    tables = set(inspector.get_table_names())
    assert {
        "users",
        "user_sessions",
        "documents",
        "role_collection_grants",
        "document_ingestion_jobs",
        "document_extractions",
        "document_chunks",
        "analytics_insurance_claims",
        "analytics_clinical_encounters",
        "alembic_version",
    }.issubset(tables)


def test_users_email_unique_index() -> None:
    engine = get_engine()
    inspector = inspect(engine)
    uniques = inspector.get_unique_constraints("users")
    assert any(c["name"] and "email" in c["column_names"] for c in uniques)