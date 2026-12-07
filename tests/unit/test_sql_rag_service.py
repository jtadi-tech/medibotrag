"""SQL RAG routing (template reports, no LLM)."""

import uuid
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.authorization.policy import ROLE_BILLING, ROLE_CLINICAL
from app.core.config import Settings
from app.db.base import Base
from app.models.analytics import AnalyticsInsuranceClaim
from app.schemas.retrieval import RetrievalMode, RetrievalOutcome
from app.schemas.user_context import UserContext
from app.services.sql_rag.service import try_sql_rag_query


@pytest.fixture
def db_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    session.add(
        AnalyticsInsuranceClaim(
            id=uuid.uuid4(),
            department="Billing",
            claim_id="CLM-1",
            amount_usd=Decimal("100.00"),
            icd10_code="I10",
            status="approved",
            filed_at=date(2025, 1, 1),
        ),
    )
    session.commit()
    try:
        yield session
    finally:
        session.close()


def test_sql_rag_claim_count_for_billing_user(db_session: Session) -> None:
    settings = Settings(_env_file=None, sql_rag_enabled=True)
    user = UserContext(
        user_id=uuid.uuid4(),
        email="billing@test.local",
        role=ROLE_BILLING,
        department="Billing",
    )
    response = try_sql_rag_query(
        db_session,
        user=user,
        query="how many claims were filed?",
        app_settings=settings,
    )
    assert response is not None
    assert response.mode == RetrievalMode.SQL
    assert response.outcome == RetrievalOutcome.SUCCESS
    assert response.sql_result is not None
    assert response.sql_result.rows[0][0] == "1"


def test_document_question_does_not_route_to_sql(db_session: Session) -> None:
    settings = Settings(_env_file=None, sql_rag_enabled=True)
    user = UserContext(
        user_id=uuid.uuid4(),
        email="doctor@test.local",
        role=ROLE_CLINICAL,
        department="Clinical",
    )
    response = try_sql_rag_query(
        db_session,
        user=user,
        query="first-line hypertension treatment protocol",
        app_settings=settings,
    )
    assert response is None