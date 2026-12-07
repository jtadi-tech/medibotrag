"""Retrieval outcome messaging (no Qdrant)."""

import uuid
from unittest.mock import MagicMock

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.authorization.policy import ROLE_CLINICAL
from app.db.base import Base
from sqlalchemy import delete

from app.models.role_collection_grant import RoleCollectionGrant
from app.schemas.retrieval import RetrievalOutcome
from app.schemas.user_context import UserContext
from app.services.access_policy import ensure_default_grants
from app.services.retrieval import retrieve_chunks_for_user
from app.services.vector_store import QdrantVectorStore


@pytest.fixture
def db_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    session = factory()
    ensure_default_grants(session)
    try:
        yield session
    finally:
        session.close()


def test_unknown_role_gets_no_collection_access(db_session: Session) -> None:
    user = UserContext(
        user_id=uuid.uuid4(),
        email="x@test.local",
        role="intern",
        department="Clinical",
    )
    result = retrieve_chunks_for_user(db_session, user=user, query="hypertension").response
    assert result.outcome == RetrievalOutcome.NO_COLLECTION_ACCESS
    assert "does not have access" in result.message


def test_role_without_grants_gets_no_collection_access(db_session: Session) -> None:
    db_session.execute(
        delete(RoleCollectionGrant).where(RoleCollectionGrant.role == ROLE_CLINICAL),
    )
    db_session.commit()
    user = UserContext(
        user_id=uuid.uuid4(),
        email="doctor@test.local",
        role=ROLE_CLINICAL,
        department="Clinical",
    )
    result = retrieve_chunks_for_user(db_session, user=user, query="hypertension").response
    assert result.outcome == RetrievalOutcome.NO_COLLECTION_ACCESS


def test_no_indexed_content_when_qdrant_empty(db_session: Session) -> None:
    from app.core.config import Settings
    from qdrant_client import QdrantClient

    settings = Settings(_env_file=None, embedding_provider="deterministic", embedding_dimensions=384)
    store = QdrantVectorStore(settings, client=QdrantClient(":memory:"))
    user = UserContext(
        user_id=uuid.uuid4(),
        email="doctor@test.local",
        role=ROLE_CLINICAL,
        department="Clinical",
    )
    result = retrieve_chunks_for_user(
        db_session,
        user=user,
        query="hypertension",
        app_settings=settings,
        vector_store=store,
    ).response
    assert result.outcome == RetrievalOutcome.NO_INDEXED_CONTENT
    assert "no indexed documents" in result.message.lower()


def test_empty_query_message() -> None:
    session = MagicMock()
    user = UserContext(
        user_id=uuid.uuid4(),
        email="doctor@test.local",
        role=ROLE_CLINICAL,
        department="Clinical",
    )
    result = retrieve_chunks_for_user(session, user=user, query="   ").response
    assert result.outcome == RetrievalOutcome.QUERY_EMPTY