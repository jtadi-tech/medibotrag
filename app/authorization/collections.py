"""Document collection identifiers for RBAC (retrieval wired in a later phase)."""

from enum import Enum


class DocumentCollection(str, Enum):
    CLINICAL_PROTOCOLS = "clinical_protocols"
    DRUG_FORMULARY = "drug_formulary"
    DIAGNOSTIC_GUIDELINES = "diagnostic_guidelines"
    GENERAL = "general"
    NURSING_PROCEDURES = "nursing_procedures"
    PATIENT_CARE_GUIDELINES = "patient_care_guidelines"
    INSURANCE_BILLING_CODES = "insurance_billing_codes"
    CLAIM_PROCEDURES = "claim_procedures"
    BILLING_FAQS = "billing_faqs"
    EQUIPMENT_MANUALS = "equipment_manuals"
    CALIBRATION_GUIDES = "calibration_guides"
    MAINTENANCE_SCHEDULES = "maintenance_schedules"


ALL_DOCUMENT_COLLECTIONS: frozenset[DocumentCollection] = frozenset(DocumentCollection)