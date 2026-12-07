"""ORM metadata checks (no database required)."""

from sqlalchemy import inspect

from app.db.base import Base
from app.models import (
    Document,
    DocumentChunk,
    DocumentExtraction,
    DocumentIngestionJob,
    DocumentIngestionStatus,
    DocumentUploadStatus,
    IngestionJobStatus,
    RoleCollectionGrant,
    User,
    UserSession,
)


def test_orm_tables_registered_in_metadata() -> None:
    table_names = set(Base.metadata.tables.keys())
    assert table_names == {
        "users",
        "user_sessions",
        "documents",
        "role_collection_grants",
        "document_ingestion_jobs",
        "document_extractions",
        "document_chunks",
        "analytics_insurance_claims",
        "analytics_clinical_encounters",
    }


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


def test_documents_table_columns() -> None:
    columns = {c.name for c in Document.__table__.columns}
    assert columns == {
        "id",
        "title",
        "original_filename",
        "storage_key",
        "mime_type",
        "file_size",
        "department",
        "access_classification",
        "description",
        "upload_status",
        "ingestion_status",
        "ingestion_error",
        "ingestion_processed_at",
        "uploaded_by_user_id",
        "created_at",
        "updated_at",
    }


def test_document_status_enum_values() -> None:
    assert DocumentUploadStatus.UPLOADED.value == "uploaded"
    assert DocumentIngestionStatus.PENDING.value == "pending"


def test_role_collection_grants_table_columns() -> None:
    columns = {c.name for c in RoleCollectionGrant.__table__.columns}
    assert columns == {"id", "role", "collection", "created_at"}


def test_user_sessions_foreign_key_to_users() -> None:
    fks = list(inspect(UserSession).columns["user_id"].foreign_keys)
    assert len(fks) == 1
    assert fks[0].column.table.name == "users"