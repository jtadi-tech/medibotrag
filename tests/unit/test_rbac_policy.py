"""Role-based document collection access rules."""

import pytest

from app.authorization.collections import DocumentCollection
from app.authorization.policy import (
    ROLE_ADMIN,
    ROLE_BILLING,
    ROLE_CLINICAL,
    ROLE_NURSE,
    ROLE_TECHNICIAN,
    accessible_collections,
    can_access_collection,
)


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
def test_role_collection_matrix(role: str, collection: DocumentCollection, expected: bool) -> None:
    assert can_access_collection(role, collection) is expected


@pytest.mark.parametrize(
    "role",
    [ROLE_CLINICAL, ROLE_NURSE, ROLE_BILLING, ROLE_TECHNICIAN, ROLE_ADMIN],
)
def test_general_documents_available_to_all_known_roles(role: str) -> None:
    assert can_access_collection(role, DocumentCollection.GENERAL) is True


def test_admin_can_access_every_defined_collection() -> None:
    for collection in DocumentCollection:
        assert can_access_collection(ROLE_ADMIN, collection) is True


def test_unknown_role_is_denied() -> None:
    assert accessible_collections("intern") == frozenset()
    assert can_access_collection("intern", DocumentCollection.GENERAL) is False
    assert can_access_collection("intern", DocumentCollection.CLINICAL_PROTOCOLS) is False


def test_unknown_collection_string_is_denied() -> None:
    assert can_access_collection(ROLE_CLINICAL, "not_a_real_collection") is False