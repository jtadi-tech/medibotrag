"""Admin dashboard view context (no ORM in templates)."""

from sqlalchemy.orm import Session

from app.api.chat import chat_user_from_context
from app.authorization.collections import DocumentCollection
from app.authorization.policy import KNOWN_ROLES
from app.services import access_policy as access_policy_service
from app.models.user import User
from app.schemas.admin import AdminDocumentRow, AdminUserRow, CollectionOption
from app.schemas.departments import DEPARTMENTS
from app.schemas.user_context import UserContext
from app.services import documents as document_service


def _classification_label(value: str) -> str:
    return value.replace("_", " ").title()


def collection_options() -> tuple[CollectionOption, ...]:
    return tuple(
        CollectionOption(value=item.value, label=_classification_label(item.value))
        for item in DocumentCollection
    )


def admin_dashboard_context(
    db: Session,
    admin: UserContext,
    *,
    csrf_token: str,
    flash_message: str | None = None,
    flash_error: str | None = None,
) -> dict[str, object]:
    users = document_service.list_registered_users(db)
    documents = document_service.list_documents_ordered(db)
    grants = access_policy_service.grants_by_role(db)
    return {
        "title": "Administration",
        "user": chat_user_from_context(db, admin),
        "csrf_token": csrf_token,
        "users": tuple(_user_row(user) for user in users),
        "documents": tuple(
            _document_row(document, uploader) for document, uploader in documents
        ),
        "departments": DEPARTMENTS,
        "collections": collection_options(),
        "known_roles": tuple(sorted(KNOWN_ROLES)),
        "access_grants_by_role": grants,
        "flash_message": flash_message,
        "flash_error": flash_error,
    }


def _user_row(user: User) -> AdminUserRow:
    return AdminUserRow(
        email=user.email,
        full_name=user.full_name,
        role=user.role,
        department=user.department,
        is_active=user.is_active,
    )


def _document_row(document, uploader: User | None) -> AdminDocumentRow:
    return AdminDocumentRow(
        id=document.id,
        title=document.title,
        original_filename=document.original_filename,
        department=document.department,
        access_classification=document.access_classification,
        access_classification_label=_classification_label(document.access_classification),
        upload_status=document.upload_status,
        ingestion_status=document.ingestion_status,
        file_size=document.file_size,
        uploaded_by_email=uploader.email if uploader else None,
        created_at=document.created_at,
    )