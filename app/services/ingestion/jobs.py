"""Ingestion job persistence and document rollup updates."""

from __future__ import annotations

import hashlib
import logging
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import config
from app.core.config import Settings
from app.db.session import get_session_factory
from app.ingestion.docling_parser import PARSER_NAME, get_parser_version
from app.models.document import Document, DocumentIngestionStatus, DocumentUploadStatus
from app.models.document_chunk import DocumentChunk
from app.models.document_extraction import DocumentExtraction
from app.models.document_ingestion_job import DocumentIngestionJob, IngestionJobStatus
from app.schemas.user_context import UserContext
from app.services.document_storage import ensure_upload_dir
from app.services.ingestion.errors import (
    ActiveIngestionJobError,
    DocumentNotIngestibleError,
    IngestionServiceError,
)

logger = logging.getLogger(__name__)

ACTIVE_JOB_STATUSES = frozenset(
    {
        IngestionJobStatus.QUEUED.value,
        IngestionJobStatus.PROCESSING.value,
    },
)

SAFE_FAILURE_MESSAGE = "Document ingestion failed. Verify the file format and try again."


def file_sha256(path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def has_active_job(session: Session, document_id: uuid.UUID) -> bool:
    active = session.scalar(
        select(DocumentIngestionJob.id)
        .where(DocumentIngestionJob.document_id == document_id)
        .where(DocumentIngestionJob.status.in_(ACTIVE_JOB_STATUSES))
        .limit(1),
    )
    return active is not None


def enqueue_ingestion(
    session: Session,
    *,
    document_id: uuid.UUID,
    requested_by: UserContext,
    app_settings: Settings | None = None,
) -> DocumentIngestionJob:
    cfg = app_settings or config.settings
    document = session.get(Document, document_id)
    if document is None:
        raise IngestionServiceError("Document not found.")
    if document.upload_status != DocumentUploadStatus.UPLOADED.value:
        raise DocumentNotIngestibleError("Document upload is not available for ingestion.")
    if document.mime_type not in {
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    }:
        raise DocumentNotIngestibleError("Only PDF and DOCX documents can be ingested.")
    if has_active_job(session, document_id):
        raise ActiveIngestionJobError("Ingestion is already queued or in progress.")

    path = ensure_upload_dir(cfg) / document.storage_key
    if not path.is_file():
        raise DocumentNotIngestibleError("Original document file is missing.")

    attempt_number = (
        session.scalar(
            select(func.count())
            .select_from(DocumentIngestionJob)
            .where(DocumentIngestionJob.document_id == document_id),
        )
        or 0
    ) + 1

    job = DocumentIngestionJob(
        document_id=document.id,
        status=IngestionJobStatus.QUEUED.value,
        attempt_number=attempt_number,
        source_storage_key=document.storage_key,
        source_sha256=file_sha256(path),
        parser_name=PARSER_NAME,
        parser_version=get_parser_version(),
        requested_by_user_id=requested_by.user_id,
    )
    session.add(job)
    _sync_document_rollup(session, document, job_status=IngestionJobStatus.QUEUED.value)
    session.commit()
    session.refresh(job)
    return job


def claim_next_job(session: Session) -> DocumentIngestionJob | None:
    job = session.scalar(
        select(DocumentIngestionJob)
        .where(DocumentIngestionJob.status == IngestionJobStatus.QUEUED.value)
        .order_by(DocumentIngestionJob.queued_at.asc())
        .with_for_update(skip_locked=True)
        .limit(1),
    )
    if job is None:
        return None

    job.status = IngestionJobStatus.PROCESSING.value
    job.started_at = datetime.now(UTC)
    document = session.get(Document, job.document_id)
    if document is not None:
        _sync_document_rollup(session, document, job_status=IngestionJobStatus.PROCESSING.value)
    session.commit()
    session.refresh(job)
    return job


def mark_job_completed(
    session: Session,
    job: DocumentIngestionJob,
    *,
    extraction: DocumentExtraction,
) -> None:
    job.status = IngestionJobStatus.COMPLETED.value
    job.completed_at = datetime.now(UTC)
    job.error_message = None
    document = session.get(Document, job.document_id)
    if document is not None:
        _sync_document_rollup(
            session,
            document,
            job_status=IngestionJobStatus.COMPLETED.value,
            processed_at=job.completed_at,
            error_message=None,
        )
    session.commit()


def mark_job_failed(
    session: Session,
    job: DocumentIngestionJob,
    *,
    error_message: str = SAFE_FAILURE_MESSAGE,
) -> None:
    job.status = IngestionJobStatus.FAILED.value
    job.completed_at = datetime.now(UTC)
    job.error_message = error_message
    document = session.get(Document, job.document_id)
    if document is not None:
        _sync_document_rollup(
            session,
            document,
            job_status=IngestionJobStatus.FAILED.value,
            processed_at=job.completed_at,
            error_message=error_message,
        )
    session.commit()


def recover_stale_jobs(
    session: Session,
    *,
    app_settings: Settings | None = None,
) -> int:
    cfg = app_settings or config.settings
    cutoff = datetime.now(UTC) - timedelta(seconds=cfg.ingestion_stale_job_seconds)
    stale_jobs = list(
        session.scalars(
            select(DocumentIngestionJob)
            .where(DocumentIngestionJob.status == IngestionJobStatus.PROCESSING.value)
            .where(DocumentIngestionJob.started_at.is_not(None))
            .where(DocumentIngestionJob.started_at < cutoff),
        ),
    )
    for job in stale_jobs:
        logger.warning("Recovering stale ingestion job %s", job.id)
        mark_job_failed(
            session,
            job,
            error_message="Ingestion was interrupted. Retry when ready.",
        )
    return len(stale_jobs)


def latest_jobs_by_document(
    session: Session,
    document_ids: list[uuid.UUID],
) -> dict[uuid.UUID, DocumentIngestionJob]:
    if not document_ids:
        return {}
    jobs = session.scalars(
        select(DocumentIngestionJob)
        .where(DocumentIngestionJob.document_id.in_(document_ids))
        .order_by(
            DocumentIngestionJob.document_id.asc(),
            DocumentIngestionJob.created_at.desc(),
        ),
    ).all()
    latest: dict[uuid.UUID, DocumentIngestionJob] = {}
    for job in jobs:
        latest.setdefault(job.document_id, job)
    return latest


def run_next_queued_job_once() -> uuid.UUID | None:
    """Claim and return the next queued job id (worker/helper for tests)."""
    session = get_session_factory()()
    try:
        job = claim_next_job(session)
        return job.id if job else None
    finally:
        session.close()


def chunk_counts_by_document(
    session: Session,
    document_ids: list[uuid.UUID],
) -> dict[uuid.UUID, int]:
    if not document_ids:
        return {}
    rows = session.execute(
        select(DocumentChunk.document_id, func.count())
        .where(DocumentChunk.document_id.in_(document_ids))
        .group_by(DocumentChunk.document_id),
    ).all()
    return {document_id: int(count) for document_id, count in rows}


def documents_with_current_extraction(
    session: Session,
    document_ids: list[uuid.UUID],
) -> set[uuid.UUID]:
    if not document_ids:
        return set()
    rows = session.scalars(
        select(DocumentExtraction.document_id).where(
            DocumentExtraction.document_id.in_(document_ids),
            DocumentExtraction.is_current.is_(True),
        ),
    ).all()
    return set(rows)


def _document_status_from_job(job_status: str) -> str:
    if job_status == IngestionJobStatus.QUEUED.value:
        return DocumentIngestionStatus.PENDING.value
    return job_status


def _sync_document_rollup(
    session: Session,
    document: Document,
    *,
    job_status: str,
    processed_at: datetime | None = None,
    error_message: str | None = None,
) -> None:
    document.ingestion_status = _document_status_from_job(job_status)
    if processed_at is not None:
        document.ingestion_processed_at = processed_at
    if error_message is not None:
        document.ingestion_error = error_message
    elif job_status == IngestionJobStatus.COMPLETED.value:
        document.ingestion_error = None