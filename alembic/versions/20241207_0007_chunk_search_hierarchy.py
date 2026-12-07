"""Chunk hierarchy columns and full-text search vector.

Revision ID: 20241207_0007
Revises: 20241205_0006
Create Date: 2025-12-07
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20241207_0007"
down_revision: Union[str, Sequence[str], None] = "20241205_0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "document_chunks",
        sa.Column(
            "section_path",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'[]'::jsonb"),
        ),
    )
    op.add_column(
        "document_chunks",
        sa.Column(
            "chunk_kind",
            sa.String(length=32),
            nullable=False,
            server_default="leaf",
        ),
    )
    op.add_column("document_chunks", sa.Column("search_vector", postgresql.TSVECTOR(), nullable=True))
    op.execute(
        """
        UPDATE document_chunks
        SET search_vector = to_tsvector('english', coalesce(text, ''))
        WHERE search_vector IS NULL
        """,
    )
    op.create_index(
        "ix_document_chunks_search_vector",
        "document_chunks",
        ["search_vector"],
        unique=False,
        postgresql_using="gin",
    )
    op.create_index(
        "ix_document_chunks_access_classification",
        "document_chunks",
        ["access_classification"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_document_chunks_access_classification", table_name="document_chunks")
    op.drop_index("ix_document_chunks_search_vector", table_name="document_chunks")
    op.drop_column("document_chunks", "search_vector")
    op.drop_column("document_chunks", "chunk_kind")
    op.drop_column("document_chunks", "section_path")