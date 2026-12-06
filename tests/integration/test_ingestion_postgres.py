"""Ingestion lifecycle and pipeline (PostgreSQL)."""

import io
import uuid
from dataclasses import dataclass
from pathlib import Path

import pytest
from docling.datamodel.base_models import InputFormat
from docling.document_converter import DocumentConverter
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import OperationalError

from app.authorization.policy import ROLE_ADMIN
from app.core import config as config_module
from app.core.config import Settings
from app.core.passwords import hash_password
from app.db.session import get_engine, get_session_factory
from app.ingestion.docling_parser import DocumentParseError, ParseResult
from app.main import create_app
from app.models.document import Document
from app.models.document_extraction import DocumentExtraction
from app.models.document_ingestion_job import DocumentIngestionJob, IngestionJobStatus
from app.models.user import User
from app.services.ingestion.jobs import (
    ActiveIngestionJobError,
    enqueue_ingestion,
    has_active_job,
    recover_stale_jobs,
    run_next_queued_job_once,
)
from app.services.embeddings import DeterministicEmbeddingProvider
from app.services.ingestion.processor import process_ingestion_job
from app.services.vector_store import QdrantVectorStore
from qdrant_client import QdrantClient
from app.models.document_chunk import DocumentChunk
from app.schemas.user_context import UserContext


def _database_available() -> bool:
    try:
        from sqlalchemy import text

        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except OperationalError:
        return False


pytestmark = [
    pytest.mark.postgres,
    pytest.mark.skipif(
        not _database_available(),
        reason="PostgreSQL not available",
    ),
]


class _MarkdownAsAnyParser:
    """Test parser: treat any uploaded file as Markdown via Docling."""

    def parse_file(self, path: Path) -> ParseResult:
        text = path.read_text(encoding="utf-8", errors="ignore")
        converter = DocumentConverter()
        result = converter.convert_string(text, format=InputFormat.MD)
        return ParseResult(
            docling_document=result.document,
            parser_name="docling",
            parser_version="test",
        )


class _FailingParser:
    def parse_file(self, _path: Path) -> ParseResult:
        raise DocumentParseError("Document parsing failed.")


@dataclass
class _AdminContext:
    client: TestClient
    document_id: uuid.UUID
    admin: UserContext


@pytest.fixture
def admin_ingestion(tmp_path, monkeypatch: pytest.MonkeyPatch) -> _AdminContext:
    monkeypatch.setattr(
        config_module,
        "settings",
        Settings(_env_file=None, document_upload_dir=str(tmp_path)),
    )
    email = f"admin-ingest-{uuid.uuid4()}@test.local"
    password = "ingest-admin"
    session = get_session_factory()()
    user = User(
        email=email,
        password_hash=hash_password(password),
        full_name="Admin Ingest",
        role=ROLE_ADMIN,
        department="Executive / IT",
        initials="AI",
        is_active=True,
    )
    session.add(user)
    session.commit()
    admin = UserContext(
        user_id=user.id,
        email=user.email,
        role=user.role,
        department=user.department,
    )

    storage_key = f"{uuid.uuid4().hex}.pdf"
    file_path = tmp_path / storage_key
    file_path.write_text("# Sample\n\nBody text for ingestion.\n", encoding="utf-8")
    document = Document(
        title="Ingest me",
        original_filename="sample.pdf",
        storage_key=storage_key,
        mime_type="application/pdf",
        file_size=file_path.stat().st_size,
        department="Clinical",
        access_classification="clinical_protocols",
        upload_status="uploaded",
        ingestion_status="pending",
        uploaded_by_user_id=user.id,
    )
    session.add(document)
    session.commit()
    document_id = document.id
    session.close()

    client = TestClient(create_app())
    client.post("/login", data={"email": email, "password": password})
    yield _AdminContext(client=client, document_id=document_id, admin=admin)

    cleanup = get_session_factory()()
    db_user = cleanup.scalar(select(User).where(User.email == email))
    if db_user is not None:
        for doc in cleanup.scalars(select(Document)).all():
            cleanup.delete(doc)
        cleanup.delete(db_user)
        cleanup.commit()
    cleanup.close()


def test_enqueue_prevents_duplicate_active_jobs(admin_ingestion: _AdminContext) -> None:
    session = get_session_factory()()
    try:
        enqueue_ingestion(
            session,
            document_id=admin_ingestion.document_id,
            requested_by=admin_ingestion.admin,
            app_settings=config_module.settings,
        )
        assert has_active_job(session, admin_ingestion.document_id)
        with pytest.raises(ActiveIngestionJobError):
            enqueue_ingestion(
                session,
                document_id=admin_ingestion.document_id,
                requested_by=admin_ingestion.admin,
                app_settings=config_module.settings,
            )
    finally:
        session.close()


def test_pipeline_persists_extraction(admin_ingestion: _AdminContext) -> None:
    session = get_session_factory()()
    try:
        job = enqueue_ingestion(
            session,
            document_id=admin_ingestion.document_id,
            requested_by=admin_ingestion.admin,
            app_settings=config_module.settings,
        )
        expected_job_id = job.id
    finally:
        session.close()

    job_id = run_next_queued_job_once()
    assert job_id == expected_job_id
    vector_settings = Settings(
        _env_file=None,
        document_upload_dir=config_module.settings.document_upload_dir,
        embedding_provider="deterministic",
        embedding_dimensions=384,
        vector_indexing_enabled=True,
    )
    memory_store = QdrantVectorStore(
        vector_settings,
        client=QdrantClient(":memory:"),
    )
    process_ingestion_job(
        job_id,
        parser=_MarkdownAsAnyParser(),
        app_settings=vector_settings,
        vector_store=memory_store,
        embedding_provider=DeterministicEmbeddingProvider(384),
    )

    db = get_session_factory()()
    try:
        document = db.get(Document, admin_ingestion.document_id)
        assert document is not None
        assert document.ingestion_status == "completed"
        extraction = db.scalar(
            select(DocumentExtraction).where(
                DocumentExtraction.document_id == document.id,
                DocumentExtraction.is_current.is_(True),
            ),
        )
        assert extraction is not None
        assert extraction.normalized_content["blocks"]
        chunk_count = db.scalar(
            select(func.count())
            .select_from(DocumentChunk)
            .where(DocumentChunk.document_id == document.id),
        )
        assert chunk_count and chunk_count > 0
    finally:
        db.close()


def test_failed_parse_does_not_mark_completed(admin_ingestion: _AdminContext) -> None:
    session = get_session_factory()()
    try:
        enqueue_ingestion(
            session,
            document_id=admin_ingestion.document_id,
            requested_by=admin_ingestion.admin,
            app_settings=config_module.settings,
        )
    finally:
        session.close()
    job_id = run_next_queued_job_once()
    assert job_id is not None
    process_ingestion_job(
        job_id,
        parser=_FailingParser(),
        app_settings=config_module.settings,
    )

    db = get_session_factory()()
    try:
        document = db.get(Document, admin_ingestion.document_id)
        job = db.get(DocumentIngestionJob, job_id)
        assert document is not None and job is not None
        assert document.ingestion_status == "failed"
        assert job.status == IngestionJobStatus.FAILED.value
        assert db.scalar(
            select(DocumentExtraction).where(DocumentExtraction.ingestion_job_id == job_id),
        ) is None
    finally:
        db.close()


def test_admin_enqueue_endpoint(admin_ingestion: _AdminContext) -> None:
    csrf = admin_ingestion.client.cookies.get(config_module.settings.csrf_cookie_name)
    response = admin_ingestion.client.post(
        f"/admin/documents/{admin_ingestion.document_id}/ingest",
        data={"csrf_token": csrf or ""},
        follow_redirects=False,
    )
    assert response.status_code == 303


def test_recover_stale_processing_job(admin_ingestion: _AdminContext) -> None:
    from datetime import UTC, datetime, timedelta

    session = get_session_factory()()
    try:
        job = enqueue_ingestion(
            session,
            document_id=admin_ingestion.document_id,
            requested_by=admin_ingestion.admin,
            app_settings=config_module.settings,
        )
        job.status = IngestionJobStatus.PROCESSING.value
        job.started_at = datetime.now(UTC) - timedelta(hours=2)
        session.commit()
        count = recover_stale_jobs(
            session,
            app_settings=Settings(_env_file=None, ingestion_stale_job_seconds=60),
        )
        assert count == 1
        refreshed = session.get(DocumentIngestionJob, job.id)
        assert refreshed is not None
        assert refreshed.status == IngestionJobStatus.FAILED.value
    finally:
        session.close()


def test_docling_rejects_unsupported_extension(tmp_path) -> None:
    from app.ingestion.docling_parser import DoclingDocumentParser

    bad = tmp_path / "note.txt"
    bad.write_text("hello", encoding="utf-8")
    parser = DoclingDocumentParser()
    with pytest.raises(DocumentParseError):
        parser.parse_file(bad)