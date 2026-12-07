"""Sample analytics tables for SQL RAG."""

from __future__ import annotations

import uuid
from datetime import date
from decimal import Decimal

from sqlalchemy import Date, Integer, Numeric, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class AnalyticsInsuranceClaim(Base):
    __tablename__ = "analytics_insurance_claims"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    department: Mapped[str] = mapped_column(String(128), nullable=False)
    claim_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    amount_usd: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    icd10_code: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    filed_at: Mapped[date] = mapped_column(Date, nullable=False)


class AnalyticsClinicalEncounter(Base):
    __tablename__ = "analytics_clinical_encounters"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    department: Mapped[str] = mapped_column(String(128), nullable=False)
    encounter_type: Mapped[str] = mapped_column(String(64), nullable=False)
    patient_count: Mapped[int] = mapped_column(Integer, nullable=False)
    month: Mapped[date] = mapped_column(Date, nullable=False)