"""Chunk, embed, and index document extractions."""

from __future__ import annotations

import logging
import uuid

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.ingestion.chunking import chunk_normalized_content
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.document_extraction import DocumentExtraction
from app.services.embeddings import EmbeddingError, build_embedding_provider
from app.services.keyword_search import refresh_chunk_search_vector
from app.services.vector_store import QdrantVectorStore, VectorStoreError

logger = logging.getLogger(__name__)


class DocumentIndexingError(Exception):
    """Safe failure for ingestion pipeline."""


def index_extraction_vectors(
    session: Session,
    *,
    document: Document,
    extraction: DocumentExtraction,
    normalized_content: dict,
    app_settings: Settings,
    vector_store: QdrantVectorStore | None = None,
    embedding_provider=None,
) -> int:
    """Create chunk rows and upsert vectors. Returns chunk count."""
    if not app_settings.vector_indexing_enabled:
        return 0

    chunks = chunk_normalized_content(
        normalized_content,
        chunk_size=app_settings.chunk_size,
        chunk_overlap=app_settings.chunk_overlap,
    )
    if not chunks:
        raise DocumentIndexingError("No chunkable content was produced from the document.")

    session.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document.id))

    embedder = embedding_provider or build_embedding_provider(app_settings)
    try:
        store = vector_store or QdrantVectorStore(app_settings)
    except VectorStoreError as exc:
        raise DocumentIndexingError(str(exc)) from exc
    try:
        vectors = embedder.embed_texts([chunk.text for chunk in chunks])
        store.delete_document_points(document.id)

        chunk_rows: list[DocumentChunk] = []
        qdrant_rows: list[dict] = []
        for chunk in chunks:
            point_id = str(uuid.uuid4())
            row = DocumentChunk(
                document_id=document.id,
                extraction_id=extraction.id,
                chunk_index=chunk.chunk_index,
                text=chunk.text,
                access_classification=document.access_classification,
                department=document.department,
                page_no=chunk.page_no,
                qdrant_point_id=point_id,
                section_path=list(chunk.section_path),
                chunk_kind=chunk.chunk_kind,
            )
            chunk_rows.append(row)
            qdrant_rows.append(
                {
                    "qdrant_point_id": point_id,
                    "chunk_index": chunk.chunk_index,
                    "access_classification": document.access_classification,
                    "department": document.department,
                    "document_title": document.title,
                    "page_no": chunk.page_no,
                    "text": chunk.text,
                    "section_path": list(chunk.section_path),
                    "chunk_kind": chunk.chunk_kind,
                },
            )

        session.add_all(chunk_rows)
        session.flush()
        for row in chunk_rows:
            refresh_chunk_search_vector(session, row.id)
        store.upsert_chunk_points(
            document_id=document.id,
            extraction_id=extraction.id,
            rows=qdrant_rows,
            vectors=vectors,
        )
    except (EmbeddingError, VectorStoreError) as exc:
        logger.exception("Vector indexing failed for document %s", document.id)
        raise DocumentIndexingError(str(exc)) from exc

    return len(chunks)