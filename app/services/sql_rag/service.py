"""Template-based SQL RAG (no LLM generation)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.authorization.policy import ROLE_ADMIN, ROLE_BILLING, ROLE_CLINICAL, ROLE_NURSE
from app.core.config import Settings
from app.schemas.retrieval import RetrievalMode, RetrievalOutcome, RetrievalQueryResponse, SqlRagResult
from app.schemas.user_context import UserContext

_ANALYTICS_PATTERN = re.compile(
    r"\b("
    r"how many|total|count|average|mean|sum|claims?|encounters?|"
    r"admissions?|patients?|icd|billing|reimbursement|department"
    r")\b",
    re.IGNORECASE,
)

_ICD_PATTERN = re.compile(r"\bicd[\s-]?10?\b", re.IGNORECASE)


@dataclass(frozen=True)
class _Report:
    report_id: str
    title: str
    sql: str
    allowed_roles: frozenset[str]


_REPORTS: tuple[_Report, ...] = (
    _Report(
        "claim_count",
        "Total insurance claims",
        "SELECT COUNT(*) AS total_claims FROM analytics_insurance_claims",
        frozenset({ROLE_ADMIN, ROLE_BILLING}),
    ),
    _Report(
        "claims_by_department",
        "Insurance claims by department",
        """
        SELECT department, COUNT(*) AS claim_count, ROUND(SUM(amount_usd)::numeric, 2) AS total_amount_usd
        FROM analytics_insurance_claims
        GROUP BY department
        ORDER BY claim_count DESC
        """,
        frozenset({ROLE_ADMIN, ROLE_BILLING}),
    ),
    _Report(
        "average_claim_amount",
        "Average claim amount (USD)",
        "SELECT ROUND(AVG(amount_usd)::numeric, 2) AS average_claim_usd FROM analytics_insurance_claims",
        frozenset({ROLE_ADMIN, ROLE_BILLING}),
    ),
    _Report(
        "top_icd_codes",
        "Top ICD-10 codes by claim count",
        """
        SELECT icd10_code, COUNT(*) AS claim_count
        FROM analytics_insurance_claims
        GROUP BY icd10_code
        ORDER BY claim_count DESC
        LIMIT 10
        """,
        frozenset({ROLE_ADMIN, ROLE_BILLING, ROLE_CLINICAL}),
    ),
    _Report(
        "encounters_by_type",
        "Clinical encounters by type (latest months)",
        """
        SELECT encounter_type, SUM(patient_count) AS patient_count
        FROM analytics_clinical_encounters
        GROUP BY encounter_type
        ORDER BY patient_count DESC
        """,
        frozenset({ROLE_ADMIN, ROLE_CLINICAL, ROLE_NURSE}),
    ),
)


def _select_report(query: str) -> _Report | None:
    lowered = query.lower()
    if not _ANALYTICS_PATTERN.search(query):
        return None
    if _ICD_PATTERN.search(query) or "icd" in lowered:
        return _reports_by_id()["top_icd_codes"]
    if "average" in lowered or "mean" in lowered:
        return _reports_by_id()["average_claim_amount"]
    if "department" in lowered and "claim" in lowered:
        return _reports_by_id()["claims_by_department"]
    if "encounter" in lowered or "admission" in lowered or "inpatient" in lowered:
        return _reports_by_id()["encounters_by_type"]
    if "how many" in lowered or "total" in lowered or re.search(r"\bcount\b", lowered):
        if "claim" in lowered or "billing" in lowered:
            return _reports_by_id()["claim_count"]
        if "encounter" in lowered or "patient" in lowered:
            return _reports_by_id()["encounters_by_type"]
    return None


def _reports_by_id() -> dict[str, _Report]:
    return {report.report_id: report for report in _REPORTS}


def try_sql_rag_query(
    session: Session,
    *,
    user: UserContext,
    query: str,
    app_settings: Settings,
) -> RetrievalQueryResponse | None:
    if not app_settings.sql_rag_enabled:
        return None

    report = _select_report(query)
    if report is None:
        return None
    if user.role not in report.allowed_roles:
        return RetrievalQueryResponse(
            outcome=RetrievalOutcome.NO_COLLECTION_ACCESS,
            message=(
                "This analytical question is not available for your role. "
                "Contact an administrator if you need analytics access."
            ),
            query=query,
            mode=RetrievalMode.SQL,
        )

    result = session.execute(text(report.sql))
    columns = list(result.keys())
    rows = [[_stringify_cell(cell) for cell in row] for row in result.fetchall()]

    return RetrievalQueryResponse(
        outcome=RetrievalOutcome.SUCCESS,
        message=f"Analytics result: {report.title}",
        query=query,
        mode=RetrievalMode.SQL,
        sql_result=SqlRagResult(
            report_id=report.report_id,
            report_title=report.title,
            columns=columns,
            rows=rows,
        ),
    )


def _stringify_cell(value: object) -> str:
    if value is None:
        return ""
    return str(value)