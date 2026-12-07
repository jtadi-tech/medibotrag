"""Idempotent sample analytics data for SQL RAG demos."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.analytics import AnalyticsClinicalEncounter, AnalyticsInsuranceClaim

_SAMPLE_CLAIMS: list[tuple[str, str, str, str, str, date]] = [
    ("Billing & Insurance", "CLM-1001", "1250.00", "I10", "approved", date(2025, 10, 3)),
    ("Billing & Insurance", "CLM-1002", "890.50", "E11.9", "pending", date(2025, 10, 8)),
    ("Billing & Insurance", "CLM-1003", "4320.00", "J18.9", "approved", date(2025, 11, 2)),
    ("Clinical", "CLM-2001", "2100.00", "I10", "approved", date(2025, 11, 15)),
    ("Clinical", "CLM-2002", "575.25", "M54.5", "denied", date(2025, 11, 20)),
]

_SAMPLE_ENCOUNTERS: list[tuple[str, str, int, date]] = [
    ("Clinical", "outpatient", 420, date(2025, 10, 1)),
    ("Clinical", "inpatient", 118, date(2025, 10, 1)),
    ("Clinical", "emergency", 256, date(2025, 11, 1)),
    ("Clinical", "outpatient", 390, date(2025, 11, 1)),
]


def seed_analytics_data(session: Session) -> tuple[int, int]:
    """Insert demo analytics rows when tables are empty."""
    claim_count = session.scalar(select(func.count()).select_from(AnalyticsInsuranceClaim)) or 0
    encounter_count = session.scalar(select(func.count()).select_from(AnalyticsClinicalEncounter)) or 0

    claims_added = 0
    if claim_count == 0:
        for department, claim_id, amount, icd10, status, filed_at in _SAMPLE_CLAIMS:
            session.add(
                AnalyticsInsuranceClaim(
                    id=uuid.uuid4(),
                    department=department,
                    claim_id=claim_id,
                    amount_usd=Decimal(amount),
                    icd10_code=icd10,
                    status=status,
                    filed_at=filed_at,
                ),
            )
            claims_added += 1

    encounters_added = 0
    if encounter_count == 0:
        for department, encounter_type, patient_count, month in _SAMPLE_ENCOUNTERS:
            session.add(
                AnalyticsClinicalEncounter(
                    id=uuid.uuid4(),
                    department=department,
                    encounter_type=encounter_type,
                    patient_count=patient_count,
                    month=month,
                ),
            )
            encounters_added += 1

    if claims_added or encounters_added:
        session.commit()

    return claims_added, encounters_added