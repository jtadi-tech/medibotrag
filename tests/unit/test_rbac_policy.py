"""Role-based document collection access rules (persisted grants)."""

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.authorization.collections import DocumentCollection
from app.authorization.policy import (
    ROLE_ADMIN,
    ROLE_BILLING,
    ROLE_CLINICAL,
    ROLE_NURSE,
    ROLE_TECHNICIAN,
)
from app.db.base import Base
from app.services.access_policy import (
    accessible_collections,
    can_access_collection,
    ensure_default_grants,
)


@pytest.fixture
def policy_session() -> Session:
    engine = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine)
    session = factory()
    ensure_default_grants(session)
    try:
        yield session
    finally:
        session.close()


@pytest.mark.parametrize(
    ("role", "collection", "expected"),
    [
        (ROLE_CLINICAL, DocumentCollection.CLINICAL_PROTOCOLS, True),
        (ROLE_CLINICAL, DocumentCollection.DRUG_FORMULARY, True),
        (ROLE_CLINICAL, DocumentCollection.INSURANCE_BILLING_CODES, False),
        (ROLE_NURSE, DocumentCollection.NURSING_PROCEDURES, True),
        (ROLE_NURSE, DocumentCollection.INSURANCE_BILLING_CODES, False),
        (ROLE_BILLING, DocumentCollection.INSURANCE_BILLING_CODES, True),
        (ROLE_BILLING, DocumentCollection.CLINICAL_PROTOCOLS, False),
        (ROLE_TECHNICIAN, DocumentCollection.EQUIPMENT_MANUALS, True),
        (ROLE_TECHNICIAN, DocumentCollection.INSURANCE_BILLING_CODES, False),
    ],
)
def test_role_collection_matrix(
    policy_session: Session,
    role: str,
    collection: DocumentCollection,
    expected: bool,
) -> None:
    assert can_access_collection(policy_session, role, collection) is expected


@pytest.mark.parametrize(
    "role",
    [ROLE_CLINICAL, ROLE_NURSE, ROLE_BILLING, ROLE_TECHNICIAN, ROLE_ADMIN],
)
def test_general_documents_available_to_all_known_roles(
    policy_session: Session,
    role: str,
) -> None:
    assert can_access_collection(policy_session, role, DocumentCollection.GENERAL) is True


def test_admin_can_access_every_defined_collection(policy_session: Session) -> None:
    for collection in DocumentCollection:
        assert can_access_collection(policy_session, ROLE_ADMIN, collection) is True


def test_unknown_role_is_denied(policy_session: Session) -> None:
    assert accessible_collections(policy_session, "intern") == frozenset()
    assert can_access_collection(policy_session, "intern", DocumentCollection.GENERAL) is False
    assert (
        can_access_collection(policy_session, "intern", DocumentCollection.CLINICAL_PROTOCOLS)
        is False
    )


def test_unknown_collection_string_is_denied(policy_session: Session) -> None:
    assert can_access_collection(policy_session, ROLE_CLINICAL, "not_a_real_collection") is False