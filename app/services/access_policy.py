"""Persisted role-to-collection access policy."""

from __future__ import annotations

from collections.abc import Iterable

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.authorization.collections import ALL_DOCUMENT_COLLECTIONS, DocumentCollection
from app.authorization.defaults import default_grant_pairs
from app.authorization.policy import KNOWN_ROLES
from app.models.role_collection_grant import RoleCollectionGrant


class AccessPolicyError(ValueError):
    """Raised when access policy input is invalid."""


def accessible_collections(session: Session, role: str) -> frozenset[DocumentCollection]:
    """Return collections a role may access from persisted grants."""
    if role not in KNOWN_ROLES:
        return frozenset()
    rows = session.scalars(
        select(RoleCollectionGrant.collection).where(RoleCollectionGrant.role == role),
    ).all()
    result: set[DocumentCollection] = set()
    for value in rows:
        try:
            result.add(DocumentCollection(value))
        except ValueError:
            continue
    return frozenset(result)


def can_access_collection(
    session: Session,
    role: str,
    collection: DocumentCollection | str,
) -> bool:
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
    return collection_key in accessible_collections(session, role)


def grants_by_role(session: Session) -> dict[str, frozenset[str]]:
    """Return collection values grouped by role."""
    rows = session.scalars(
        select(RoleCollectionGrant).order_by(
            RoleCollectionGrant.role.asc(),
            RoleCollectionGrant.collection.asc(),
        ),
    ).all()
    grouped: dict[str, set[str]] = {role: set() for role in KNOWN_ROLES}
    for row in rows:
        grouped.setdefault(row.role, set()).add(row.collection)
    return {role: frozenset(values) for role, values in grouped.items()}


def ensure_default_grants(session: Session) -> int:
    """
    Insert default grants when missing.

    Does not remove or overwrite admin customizations for existing pairs.
  """
    existing = {
        (row.role, row.collection)
        for row in session.scalars(select(RoleCollectionGrant)).all()
    }
    created = 0
    for role, collection in default_grant_pairs():
        if (role, collection) in existing:
            continue
        session.add(RoleCollectionGrant(role=role, collection=collection))
        created += 1
    if created:
        session.commit()
    return created


def replace_grants_for_role(
    session: Session,
    *,
    role: str,
    collections: Iterable[str],
) -> None:
    """Replace all collection grants for one role."""
    if role not in KNOWN_ROLES:
        raise AccessPolicyError("Unknown role.")

    normalized: set[str] = set()
    for value in collections:
        key = value.strip()
        if not key:
            continue
        try:
            normalized.add(DocumentCollection(key).value)
        except ValueError as exc:
            raise AccessPolicyError(f"Invalid collection: {key}") from exc

    session.execute(delete(RoleCollectionGrant).where(RoleCollectionGrant.role == role))
    for collection in sorted(normalized):
        session.add(RoleCollectionGrant(role=role, collection=collection))
    session.commit()