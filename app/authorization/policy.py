"""Central role-to-document-collection access rules."""

from __future__ import annotations

from app.authorization.collections import ALL_DOCUMENT_COLLECTIONS, DocumentCollection

ROLE_CLINICAL = "doctor"
ROLE_NURSE = "nurse"
ROLE_BILLING = "billing_executive"
ROLE_TECHNICIAN = "technician"
ROLE_ADMIN = "admin"

KNOWN_ROLES: frozenset[str] = frozenset(
    {
        ROLE_CLINICAL,
        ROLE_NURSE,
        ROLE_BILLING,
        ROLE_TECHNICIAN,
        ROLE_ADMIN,
    },
)

_ROLE_COLLECTIONS: dict[str, frozenset[DocumentCollection]] = {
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


def accessible_collections(role: str) -> frozenset[DocumentCollection]:
    """Return collections a role may access; unknown roles receive none."""
    if role not in KNOWN_ROLES:
        return frozenset()
    return _ROLE_COLLECTIONS[role]


def can_access_collection(role: str, collection: DocumentCollection | str) -> bool:
    """Return whether a role may access the given collection."""
    if isinstance(collection, str):
        try:
            collection_key = DocumentCollection(collection)
        except ValueError:
            return False
    else:
        collection_key = collection

    if collection_key not in ALL_DOCUMENT_COLLECTIONS:
        return False
    return collection_key in accessible_collections(role)