"""View models for the admin UI."""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class AdminUserRow:
    email: str
    full_name: str
    role: str
    department: str
    is_active: bool


@dataclass(frozen=True)
class AdminDocumentRow:
    id: uuid.UUID
    title: str
    original_filename: str
    department: str
    access_classification_label: str
    access_classification: str
    upload_status: str
    ingestion_status: str
    file_size: int
    uploaded_by_email: str | None
    created_at: datetime


@dataclass(frozen=True)
class CollectionOption:
    value: str
    label: str