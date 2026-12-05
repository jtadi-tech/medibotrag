"""Persist uploaded document files on local disk."""

from __future__ import annotations

import uuid
from pathlib import Path

from fastapi import UploadFile

from app.core import config
from app.core.config import Settings

ALLOWED_EXTENSIONS: frozenset[str] = frozenset({".pdf", ".docx"})
ALLOWED_CONTENT_TYPES: frozenset[str] = frozenset(
    {
        "application/pdf",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    },
)


class DocumentUploadError(ValueError):
    """Raised when an upload fails validation."""


def ensure_upload_dir(app_settings: Settings | None = None) -> Path:
    cfg = app_settings or config.settings
    path = Path(cfg.document_upload_dir)
    path.mkdir(parents=True, exist_ok=True)
    return path


def validate_upload(file: UploadFile) -> str:
    filename = file.filename or ""
    extension = Path(filename).suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise DocumentUploadError("Only PDF and DOCX files are allowed.")

    content_type = (file.content_type or "").split(";")[0].strip().lower()
    if content_type and content_type not in ALLOWED_CONTENT_TYPES:
        raise DocumentUploadError("Unsupported content type for document upload.")

    return extension


async def save_upload(
    file: UploadFile,
    *,
    app_settings: Settings | None = None,
) -> tuple[str, str, str, int]:
    """
    Validate and store the upload.

    Returns storage key, mime type, original filename, file size.
    """
    cfg = app_settings or config.settings
    extension = validate_upload(file)
    original_filename = Path(file.filename or "document").name
    storage_key = f"{uuid.uuid4().hex}{extension}"
    upload_dir = ensure_upload_dir(cfg)
    destination = upload_dir / storage_key

    content = await file.read()
    size = len(content)
    if size == 0:
        raise DocumentUploadError("Uploaded file is empty.")
    if size > cfg.document_max_upload_bytes:
        raise DocumentUploadError("File exceeds the maximum upload size.")

    destination.write_bytes(content)
    mime_type = (file.content_type or "").split(";")[0].strip().lower()
    if not mime_type:
        mime_type = (
            "application/pdf"
            if extension == ".pdf"
            else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )
    return storage_key, mime_type, original_filename, size