"""Document ingestion jobs and normalized extractions.

Revision ID: 20241205_0005
Revises: 20241205_0004
Create Date: 2025-12-05

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20241205_0005"
down_revision: Union[str, Sequence[str], None] = "20241205_0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "document_ingestion_jobs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("attempt_number", sa.Integer(), nullable=False),
        sa.Column("source_storage_key", sa.String(length=255), nullable=False),
        sa.Column("source_sha256", sa.String(length=64), nullable=False),
        sa.Column(
            "queued_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column(
            "parser_name",
            sa.String(length=64),
            server_default="docling",
            nullable=False,
        ),
        sa.Column("parser_version", sa.String(length=64), nullable=True),
        sa.Column("requested_by_user_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["requested_by_user_id"],
            ["users.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_document_ingestion_jobs_document_id",
        "document_ingestion_jobs",
        ["document_id"],
        unique=False,
    )
    op.create_index(
        "ix_document_ingestion_jobs_status",
        "document_ingestion_jobs",
        ["status"],
        unique=False,
    )
    op.create_index(
        "ix_document_ingestion_jobs_queued_at",
        "document_ingestion_jobs",
        ["queued_at"],
        unique=False,
    )
    op.create_index(
        "uq_document_ingestion_jobs_active_document",
        "document_ingestion_jobs",
        ["document_id"],
        unique=True,
        postgresql_where=sa.text("status IN ('queued', 'processing')"),
    )

    op.create_table(
        "document_extractions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("document_id", sa.Uuid(), nullable=False),
        sa.Column("ingestion_job_id", sa.Uuid(), nullable=False),
        sa.Column("is_current", sa.Boolean(), nullable=False),
        sa.Column("normalized_content", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("docling_document", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column(
            "content_schema_version",
            sa.String(length=32),
            server_default="1",
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(
            ["ingestion_job_id"],
            ["document_ingestion_jobs.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("ingestion_job_id"),
    )
    op.create_index(
        "ix_document_extractions_document_id",
        "document_extractions",
        ["document_id"],
        unique=False,
    )
    op.create_index(
        "ix_document_extractions_current_document",
        "document_extractions",
        ["document_id"],
        unique=True,
        postgresql_where=sa.text("is_current IS TRUE"),
    )


def downgrade() -> None:
    op.drop_index(
        "ix_document_extractions_current_document",
        table_name="document_extractions",
    )
    op.drop_index("ix_document_extractions_document_id", table_name="document_extractions")
    op.drop_table("document_extractions")
    op.drop_index(
        "uq_document_ingestion_jobs_active_document",
        table_name="document_ingestion_jobs",
    )
    op.drop_index("ix_document_ingestion_jobs_queued_at", table_name="document_ingestion_jobs")
    op.drop_index("ix_document_ingestion_jobs_status", table_name="document_ingestion_jobs")
    op.drop_index(
        "ix_document_ingestion_jobs_document_id",
        table_name="document_ingestion_jobs",
    )
    op.drop_table("document_ingestion_jobs")