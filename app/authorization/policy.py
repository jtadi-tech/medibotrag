"""Application role identifiers for RBAC."""

from __future__ import annotations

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