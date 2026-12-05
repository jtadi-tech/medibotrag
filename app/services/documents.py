"""Document metadata persistence."""

from __future__ import annotations

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authorization.collections import DocumentCollection
from app.models.document import Document, DocumentIngestionStatus, DocumentUploadStatus
from app.models.user import User
from app.schemas.departments import DEPARTMENTS
from app.schemas.user_context import UserContext


class DocumentValidationError(ValueError):
    """Raised when document metadata is invalid."""


def list_documents_ordered(session: Session) -> list[tuple[Document, User | None]]:
    rows = session.scalars(
        select(Document).order_by(Document.created_at.desc()),
    ).all()
    results: list[tuple[Document, User | None]] = []
    for document in rows:
        uploader = None
        if document.uploaded_by_user_id is not None:
            uploader = session.get(User, document.uploaded_by_user_id)
        results.append((document, uploader))
    return results


def list_registered_users(session: Session) -> list[User]:
    return list(
        session.scalars(select(User).order_by(User.email.asc())),
    )


def create_document_record(
    session: Session,
    *,
    uploader: UserContext,
    title: str,
    original_filename: str,
    storage_key: str,
    mime_type: str,
    file_size: int,
    department: str,
    access_classification: str,
    description: str | None = None,
) -> Document:
    normalized_title = title.strip() or original_filename
    if department not in DEPARTMENTS:
        raise DocumentValidationError("Invalid department.")
    try:
        classification = DocumentCollection(access_classification)
    except ValueError as exc:
        raise DocumentValidationError("Invalid access classification.") from exc

    document = Document(
        title=normalized_title,
        original_filename=original_filename,
        storage_key=storage_key,
        mime_type=mime_type,
        file_size=file_size,
        department=department,
        access_classification=classification.value,
        description=description.strip() if description else None,
        upload_status=DocumentUploadStatus.UPLOADED.value,
        ingestion_status=DocumentIngestionStatus.PENDING.value,
        uploaded_by_user_id=uploader.user_id,
    )
    session.add(document)
    session.commit()
    session.refresh(document)
    return document


def delete_document_record(session: Session, document_id: uuid.UUID) -> Document | None:
    document = session.get(Document, document_id)
    if document is None:
        return None
    session.delete(document)
    session.commit()
    return document