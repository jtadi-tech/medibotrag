"""Normalized document content produced by ingestion."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, Index, String, Uuid, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

JSON_DOCUMENT = JSON().with_variant(JSONB(), "postgresql")

from app.db.base import Base


class DocumentExtraction(Base):
    __tablename__ = "document_extractions"
    __table_args__ = (
        Index("ix_document_extractions_document_id", "document_id"),
        Index(
            "ix_document_extractions_current_document",
            "document_id",
            unique=True,
            postgresql_where="is_current IS TRUE",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=False,
    )
    ingestion_job_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("document_ingestion_jobs.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    is_current: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    normalized_content: Mapped[dict] = mapped_column(JSON_DOCUMENT, nullable=False)
    docling_document: Mapped[dict | None] = mapped_column(JSON_DOCUMENT, nullable=True)
    content_schema_version: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        server_default="1",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )