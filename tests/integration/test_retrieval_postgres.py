"""Retrieval API and RBAC filtering."""

import uuid

import pytest
from fastapi.testclient import TestClient
from qdrant_client import QdrantClient
from sqlalchemy import delete, select
from sqlalchemy.exc import OperationalError

from app.authorization.policy import ROLE_BILLING, ROLE_CLINICAL
from app.core.config import Settings
from app.core.passwords import hash_password
from app.db.session import get_engine, get_session_factory
from app.main import create_app
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.document_extraction import DocumentExtraction
from app.models.document_ingestion_job import DocumentIngestionJob, IngestionJobStatus
from app.models.role_collection_grant import RoleCollectionGrant
from app.models.user import User
from app.schemas.retrieval import RetrievalOutcome
from app.schemas.user_context import UserContext
from app.services.embeddings import DeterministicEmbeddingProvider
from app.services.access_policy import ensure_default_grants
from app.services.keyword_search import refresh_chunk_search_vector
from app.services.retrieval import retrieve_chunks_for_user
from app.services.vector_store import QdrantVectorStore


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


@pytest.fixture
def retrieval_settings() -> Settings:
    return Settings(
        _env_file=None,
        embedding_provider="deterministic",
        embedding_dimensions=384,
        retrieval_min_score=-0.01,
        sql_rag_enabled=False,
    )


@pytest.fixture
def vector_store(retrieval_settings: Settings) -> QdrantVectorStore:
    return QdrantVectorStore(retrieval_settings, client=QdrantClient(":memory:"))


def _index_chunk(
    *,
    classification: str,
    text: str,
    vector_store: QdrantVectorStore,
    retrieval_settings: Settings,
) -> UserContext:
    session = get_session_factory()()
    ensure_default_grants(session)
    embedder = DeterministicEmbeddingProvider(retrieval_settings.embedding_dimensions)
    user_row = User(
        email=f"retrieval-{uuid.uuid4()}@test.local",
        password_hash=hash_password("pw"),
        full_name="Retrieval User",
        role=ROLE_CLINICAL,
        department="Clinical",
        initials="RU",
        is_active=True,
    )
    session.add(user_row)
    session.flush()

    document = Document(
        title="Hypertension protocol",
        original_filename="protocol.pdf",
        storage_key=f"{uuid.uuid4().hex}.pdf",
        mime_type="application/pdf",
        file_size=10,
        department="Clinical",
        access_classification=classification,
        upload_status="uploaded",
        ingestion_status="completed",
    )
    session.add(document)
    session.flush()

    job_id = uuid.uuid4()
    extraction_id = uuid.uuid4()
    point_id = str(uuid.uuid4())
    session.add(
        DocumentIngestionJob(
            id=job_id,
            document_id=document.id,
            status=IngestionJobStatus.COMPLETED.value,
            attempt_number=1,
            source_storage_key=document.storage_key,
            source_sha256="test",
        ),
    )
    session.flush()
    session.add(
        DocumentExtraction(
            id=extraction_id,
            document_id=document.id,
            ingestion_job_id=job_id,
            is_current=True,
            normalized_content={"blocks": [{"type": "paragraph", "text": text}]},
        ),
    )
    session.flush()
    chunk = DocumentChunk(
        document_id=document.id,
        extraction_id=extraction_id,
        chunk_index=0,
        text=text,
        access_classification=classification,
        department="Clinical",
        qdrant_point_id=point_id,
        section_path=["Hypertension"],
        chunk_kind="leaf",
    )
    session.add(chunk)
    session.flush()
    refresh_chunk_search_vector(session, chunk.id)
    document_id = document.id
    document_title = document.title
    user_context = UserContext(
        user_id=user_row.id,
        email=user_row.email,
        role=user_row.role,
        department=user_row.department,
    )
    session.commit()
    session.close()

    vector_store.upsert_chunk_points(
        document_id=document_id,
        extraction_id=extraction_id,
        rows=[
            {
                "qdrant_point_id": point_id,
                "chunk_index": 0,
                "access_classification": classification,
                "department": "Clinical",
                "document_title": document_title,
                "page_no": 1,
                "text": text,
            },
        ],
        vectors=embedder.embed_texts([text]),
    )
    return user_context


def test_clinical_user_retrieves_matching_chunk(
    vector_store: QdrantVectorStore,
    retrieval_settings: Settings,
) -> None:
    phrase = "First-line hypertension treatment guidance for adults."
    user = _index_chunk(
        classification="clinical_protocols",
        text=phrase,
        vector_store=vector_store,
        retrieval_settings=retrieval_settings,
    )
    session = get_session_factory()()
    try:
        result = retrieve_chunks_for_user(
            session,
            user=user,
            query="hypertension treatment",
            app_settings=retrieval_settings,
            vector_store=vector_store,
        ).response
        assert result.outcome == RetrievalOutcome.SUCCESS
        assert result.chunks
        assert phrase in result.chunks[0].text
    finally:
        session.close()


def test_billing_user_cannot_see_clinical_only_chunk(
    vector_store: QdrantVectorStore,
    retrieval_settings: Settings,
) -> None:
    _index_chunk(
        classification="clinical_protocols",
        text="Clinical-only hypertension protocol.",
        vector_store=vector_store,
        retrieval_settings=retrieval_settings,
    )
    _index_chunk(
        classification="billing_faqs",
        text="Unrelated billing deductible FAQ.",
        vector_store=vector_store,
        retrieval_settings=retrieval_settings,
    )
    session = get_session_factory()()
    try:
        billing_user = UserContext(
            user_id=uuid.uuid4(),
            email="billing@test.local",
            role=ROLE_BILLING,
            department="Billing & Insurance",
        )
        result = retrieve_chunks_for_user(
            session,
            user=billing_user,
            query="zzzz_nonexistent_clinical_term_999",
            app_settings=retrieval_settings,
            vector_store=vector_store,
        ).response
        assert result.outcome == RetrievalOutcome.NO_MATCHES
        assert "allowed to access" in result.message
    finally:
        session.close()


def test_retrieval_api_requires_auth_and_csrf(
    vector_store: QdrantVectorStore,
    retrieval_settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    phrase = "Billing FAQ for claim submission."
    user = _index_chunk(
        classification="insurance_billing_codes",
        text=phrase,
        vector_store=vector_store,
        retrieval_settings=retrieval_settings,
    )
    session = get_session_factory()()
    db_user = session.get(User, user.user_id)
    assert db_user is not None
    db_user.role = ROLE_BILLING
    db_user.department = "Billing & Insurance"
    session.commit()
    session.close()

    api_settings = retrieval_settings.model_copy(update={"retrieval_min_score": -0.02})
    monkeypatch.setattr("app.services.retrieval.config.settings", api_settings)

    def _test_vector_store(_cfg: Settings) -> QdrantVectorStore:
        return vector_store

    monkeypatch.setattr("app.services.retrieval.QdrantVectorStore", _test_vector_store)

    client = TestClient(create_app())
    login = client.post(
        "/login",
        data={"email": user.email, "password": "pw"},
        follow_redirects=False,
    )
    assert login.status_code == 303
    csrf = client.cookies.get(api_settings.csrf_cookie_name)

    missing_csrf = client.post("/api/retrieval/query", json={"query": "claim submission"})
    assert missing_csrf.status_code == 403

    response = client.post(
        "/api/retrieval/query",
        json={"query": "claim submission"},
        headers={"X-CSRF-Token": csrf or ""},
    )
    assert response.status_code == 200
    payload = response.json()
    assert payload["outcome"] == RetrievalOutcome.SUCCESS.value
    assert payload["chunks"]