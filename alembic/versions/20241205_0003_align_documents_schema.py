"""Align documents table with Phase 4 schema.

Revision ID: 20241205_0003
Revises: 20241205_0002
Create Date: 2025-12-05

"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20241205_0003"
down_revision: Union[str, Sequence[str], None] = "20241205_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.alter_column("documents", "stored_filename", new_column_name="storage_key")
    op.alter_column("documents", "content_type", new_column_name="mime_type")
    op.alter_column("documents", "file_size_bytes", new_column_name="file_size")
    op.alter_column("documents", "collection", new_column_name="access_classification")

    op.add_column("documents", sa.Column("description", sa.Text(), nullable=True))
    op.add_column(
        "documents",
        sa.Column(
            "upload_status",
            sa.String(length=32),
            server_default="uploaded",
            nullable=False,
        ),
    )
    op.add_column(
        "documents",
        sa.Column("ingestion_processed_at", sa.DateTime(timezone=True), nullable=True),
    )

    op.execute(
        sa.text(
            "UPDATE documents SET ingestion_status = 'pending' "
            "WHERE ingestion_status IN ('pending_ingestion', 'ingesting')"
        ),
    )
    op.execute(
        sa.text(
            "UPDATE documents SET ingestion_status = 'completed' "
            "WHERE ingestion_status = 'ingested'"
        ),
    )

    op.create_index(
        "ix_documents_upload_status",
        "documents",
        ["upload_status"],
        unique=False,
    )
    op.drop_index("ix_documents_collection", table_name="documents")
    op.create_index(
        "ix_documents_access_classification",
        "documents",
        ["access_classification"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_documents_access_classification", table_name="documents")
    op.create_index(
        "ix_documents_collection",
        "documents",
        ["access_classification"],
        unique=False,
    )
    op.drop_index("ix_documents_upload_status", table_name="documents")
    op.drop_column("documents", "ingestion_processed_at")
    op.drop_column("documents", "upload_status")
    op.drop_column("documents", "description")

    op.alter_column("documents", "storage_key", new_column_name="stored_filename")
    op.alter_column("documents", "mime_type", new_column_name="content_type")
    op.alter_column("documents", "file_size", new_column_name="file_size_bytes")
    op.alter_column("documents", "access_classification", new_column_name="collection")