"""Run a single ingestion job end-to-end."""

from __future__ import annotations

import logging
import uuid

from sqlalchemy import select

from app.core import config
from app.core.config import Settings
from app.db.session import get_session_factory
from app.ingestion.docling_parser import DoclingDocumentParser, DocumentParseError
from app.ingestion.normalizer import docling_to_storage_dict, normalize_docling_document
from app.models.document import Document
from app.models.document_extraction import DocumentExtraction
from app.models.document_ingestion_job import DocumentIngestionJob
from app.services.document_storage import ensure_upload_dir
from app.services.ingestion.indexing import DocumentIndexingError, index_extraction_vectors
from app.services.ingestion.jobs import SAFE_FAILURE_MESSAGE, mark_job_completed, mark_job_failed

logger = logging.getLogger(__name__)


def process_ingestion_job(
    job_id: uuid.UUID,
    *,
    parser: DoclingDocumentParser | None = None,
    app_settings: Settings | None = None,
    vector_store=None,
    embedding_provider=None,
) -> None:
    cfg = app_settings or config.settings
    session = get_session_factory()()
    try:
        job = session.get(DocumentIngestionJob, job_id)
        if job is None or job.status != "processing":
            return

        document = session.get(Document, job.document_id)
        if document is None:
            mark_job_failed(session, job, error_message=SAFE_FAILURE_MESSAGE)
            return

        path = ensure_upload_dir(cfg) / job.source_storage_key
        doc_parser = parser or DoclingDocumentParser()
        try:
            parsed = doc_parser.parse_file(path)
        except DocumentParseError as exc:
            mark_job_failed(session, job, error_message=str(exc))
            return

        normalized = normalize_docling_document(
            document=document,
            docling_document=parsed.docling_document,
            parser_name=parsed.parser_name,
            parser_version=parsed.parser_version,
            source_sha256=job.source_sha256,
        )
        docling_payload = docling_to_storage_dict(parsed.docling_document)

        for current in session.scalars(
            select(DocumentExtraction).where(
                DocumentExtraction.document_id == document.id,
                DocumentExtraction.is_current.is_(True),
            ),
        ):
            current.is_current = False

        extraction = DocumentExtraction(
            document_id=document.id,
            ingestion_job_id=job.id,
            is_current=True,
            normalized_content=normalized.model_dump(mode="json"),
            docling_document=docling_payload,
            content_schema_version=normalized.schema_version,
        )
        session.add(extraction)
        session.flush()
        try:
            index_extraction_vectors(
                session,
                document=document,
                extraction=extraction,
                normalized_content=normalized.model_dump(mode="json"),
                app_settings=cfg,
                vector_store=vector_store,
                embedding_provider=embedding_provider,
            )
        except DocumentIndexingError as exc:
            session.rollback()
            failed_job = session.get(DocumentIngestionJob, job_id)
            if failed_job is not None:
                mark_job_failed(session, failed_job, error_message=str(exc))
            return
        mark_job_completed(session, job, extraction=extraction)
    except Exception:
        logger.exception("Unexpected ingestion failure for job %s", job_id)
        fresh = session.get(DocumentIngestionJob, job_id)
        if fresh is not None and fresh.status == "processing":
            mark_job_failed(session, fresh, error_message=SAFE_FAILURE_MESSAGE)
    finally:
        session.close()