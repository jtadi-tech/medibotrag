"""Retrieval API request and response models."""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class RetrievalOutcome(str, Enum):
    SUCCESS = "success"
    QUERY_EMPTY = "query_empty"
    NO_COLLECTION_ACCESS = "no_collection_access"
    NO_INDEXED_CONTENT = "no_indexed_content"
    NO_MATCHES = "no_matches"
    RETRIEVAL_UNAVAILABLE = "retrieval_unavailable"


class RetrievalMode(str, Enum):
    DOCUMENT = "document"
    SQL = "sql"


class RetrievalQueryRequest(BaseModel):
    query: str = Field(min_length=1, max_length=4000)


class RetrievedChunk(BaseModel):
    document_id: str
    document_title: str
    chunk_index: int
    access_classification: str
    department: str
    page_no: int | None = None
    score: float
    text: str
    section_path: list[str] = Field(default_factory=list)
    chunk_kind: str = "leaf"


class SqlRagResult(BaseModel):
    report_id: str
    report_title: str
    columns: list[str] = Field(default_factory=list)
    rows: list[list[str]] = Field(default_factory=list)


class RetrievalQueryResponse(BaseModel):
    outcome: RetrievalOutcome
    message: str
    query: str
    mode: RetrievalMode = RetrievalMode.DOCUMENT
    chunks: list[RetrievedChunk] = Field(default_factory=list)
    accessible_collections: list[str] = Field(default_factory=list)
    sql_result: SqlRagResult | None = None