"""Normalized ingestion payloads (pre-chunking)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


class SourceMetadata(BaseModel):
    document_id: str
    title: str
    original_filename: str
    storage_key: str
    mime_type: str
    department: str
    access_classification: str
    source_sha256: str


class ContentBlock(BaseModel):
    block_id: str
    type: Literal["heading", "paragraph", "list_item", "table", "other"]
    text: str | None = None
    level: int | None = None
    page_no: int | None = None
    section_path: list[str] = Field(default_factory=list)
    table_ref: str | None = None
    meta: dict[str, Any] = Field(default_factory=dict)


class ContentTable(BaseModel):
    table_id: str
    caption: str | None = None
    page_no: int | None = None
    n_rows: int | None = None
    n_cols: int | None = None
    cells: list[list[str]] = Field(default_factory=list)
    meta: dict[str, Any] = Field(default_factory=dict)


class NormalizedDocument(BaseModel):
    schema_version: str = "1"
    parser_name: str
    parser_version: str | None = None
    source: SourceMetadata
    blocks: list[ContentBlock] = Field(default_factory=list)
    tables: list[ContentTable] = Field(default_factory=list)