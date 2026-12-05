from app.authorization.collections import DocumentCollection
from app.authorization.policy import KNOWN_ROLES, ROLE_ADMIN, ROLE_BILLING, ROLE_CLINICAL, ROLE_NURSE, ROLE_TECHNICIAN
from app.services.access_policy import accessible_collections, can_access_collection

__all__ = [
    "DocumentCollection",
    "KNOWN_ROLES",
    "ROLE_ADMIN",
    "ROLE_BILLING",
    "ROLE_CLINICAL",
    "ROLE_NURSE",
    "ROLE_TECHNICIAN",
    "accessible_collections",
    "can_access_collection",
]