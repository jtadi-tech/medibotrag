"""Analytics tables for SQL RAG (sample operational data).

Revision ID: 20241207_0008
Revises: 20241207_0007
Create Date: 2025-12-07
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "20241207_0008"
down_revision: Union[str, Sequence[str], None] = "20241207_0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "analytics_insurance_claims",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("department", sa.String(length=128), nullable=False),
        sa.Column("claim_id", sa.String(length=64), nullable=False),
        sa.Column("amount_usd", sa.Numeric(12, 2), nullable=False),
        sa.Column("icd10_code", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("filed_at", sa.Date(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("claim_id"),
    )
    op.create_index(
        "ix_analytics_insurance_claims_department",
        "analytics_insurance_claims",
        ["department"],
        unique=False,
    )
    op.create_index(
        "ix_analytics_insurance_claims_icd10_code",
        "analytics_insurance_claims",
        ["icd10_code"],
        unique=False,
    )

    op.create_table(
        "analytics_clinical_encounters",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("department", sa.String(length=128), nullable=False),
        sa.Column("encounter_type", sa.String(length=64), nullable=False),
        sa.Column("patient_count", sa.Integer(), nullable=False),
        sa.Column("month", sa.Date(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_analytics_clinical_encounters_department",
        "analytics_clinical_encounters",
        ["department"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_analytics_clinical_encounters_department", table_name="analytics_clinical_encounters")
    op.drop_table("analytics_clinical_encounters")
    op.drop_index("ix_analytics_insurance_claims_icd10_code", table_name="analytics_insurance_claims")
    op.drop_index("ix_analytics_insurance_claims_department", table_name="analytics_insurance_claims")
    op.drop_table("analytics_insurance_claims")