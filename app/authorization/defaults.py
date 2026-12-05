"""Default role-to-collection grants (used for migrations and first-time seed only)."""

from __future__ import annotations

from app.authorization.collections import ALL_DOCUMENT_COLLECTIONS, DocumentCollection
from app.authorization.policy import (
    KNOWN_ROLES,
    ROLE_ADMIN,
    ROLE_BILLING,
    ROLE_CLINICAL,
    ROLE_NURSE,
    ROLE_TECHNICIAN,
)

_DEFAULT_ROLE_COLLECTIONS: dict[str, frozenset[DocumentCollection]] = {
    ROLE_CLINICAL: frozenset(
        {
            DocumentCollection.CLINICAL_PROTOCOLS,
            DocumentCollection.DRUG_FORMULARY,
            DocumentCollection.DIAGNOSTIC_GUIDELINES,
            DocumentCollection.GENERAL,
        },
    ),
    ROLE_NURSE: frozenset(
        {
            DocumentCollection.NURSING_PROCEDURES,
            DocumentCollection.PATIENT_CARE_GUIDELINES,
            DocumentCollection.GENERAL,
        },
    ),
    ROLE_BILLING: frozenset(
        {
            DocumentCollection.INSURANCE_BILLING_CODES,
            DocumentCollection.CLAIM_PROCEDURES,
            DocumentCollection.BILLING_FAQS,
            DocumentCollection.GENERAL,
        },
    ),
    ROLE_TECHNICIAN: frozenset(
        {
            DocumentCollection.EQUIPMENT_MANUALS,
            DocumentCollection.CALIBRATION_GUIDES,
            DocumentCollection.MAINTENANCE_SCHEDULES,
            DocumentCollection.GENERAL,
        },
    ),
    ROLE_ADMIN: ALL_DOCUMENT_COLLECTIONS,
}


def default_grants_for_role(role: str) -> frozenset[str]:
    """Return default collection values for a known role."""
    collections = _DEFAULT_ROLE_COLLECTIONS.get(role, frozenset())
    return frozenset(item.value for item in collections)


def default_grant_pairs() -> list[tuple[str, str]]:
    """Return (role, collection) rows for all known roles."""
    pairs: list[tuple[str, str]] = []
    for role in sorted(KNOWN_ROLES):
        for collection in sorted(default_grants_for_role(role)):
            pairs.append((role, collection))
    return pairs