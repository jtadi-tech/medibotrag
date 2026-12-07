"""Qdrant vector storage for document chunks."""

from __future__ import annotations

import uuid
from typing import Any

from qdrant_client import QdrantClient
from qdrant_client.http import models as qmodels

from app.core.config import Settings


class VectorStoreError(Exception):
    """Raised when vector indexing fails."""


class QdrantVectorStore:
    def __init__(
        self,
        settings: Settings,
        *,
        client: QdrantClient | None = None,
    ) -> None:
        self._settings = settings
        self._client = client or QdrantClient(
            url=settings.qdrant_url,
            timeout=30.0,
            check_compatibility=False,
        )
        self._ensure_collection()

    def _ensure_collection(self) -> None:
        name = self._settings.qdrant_collection
        try:
            exists = self._client.collection_exists(name)
            if exists:
                return
            self._client.create_collection(
                collection_name=name,
                vectors_config=qmodels.VectorParams(
                    size=self._settings.embedding_dimensions,
                    distance=qmodels.Distance.COSINE,
                ),
            )
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError("Vector store is unavailable.") from exc

    def delete_document_points(self, document_id: uuid.UUID) -> None:
        try:
            self._client.delete(
                collection_name=self._settings.qdrant_collection,
                points_selector=qmodels.FilterSelector(
                    filter=qmodels.Filter(
                        must=[
                            qmodels.FieldCondition(
                                key="document_id",
                                match=qmodels.MatchValue(value=str(document_id)),
                            ),
                        ],
                    ),
                ),
            )
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError("Failed to remove existing vectors for document.") from exc

    def upsert_chunk_points(
        self,
        *,
        document_id: uuid.UUID,
        extraction_id: uuid.UUID,
        rows: list[dict[str, Any]],
        vectors: list[list[float]],
    ) -> None:
        if len(rows) != len(vectors):
            raise VectorStoreError("Chunk metadata and vectors length mismatch.")
        if not rows:
            return

        points = []
        for row, vector in zip(rows, vectors, strict=True):
            point_id = row["qdrant_point_id"]
            payload = {
                "document_id": str(document_id),
                "extraction_id": str(extraction_id),
                "chunk_index": row["chunk_index"],
                "access_classification": row["access_classification"],
                "department": row["department"],
                "document_title": row["document_title"],
                "page_no": row.get("page_no"),
                "text_preview": row["text"][:500],
            }
            points.append(
                qmodels.PointStruct(
                    id=point_id,
                    vector=vector,
                    payload=payload,
                ),
            )

        try:
            self._client.upsert(
                collection_name=self._settings.qdrant_collection,
                points=points,
            )
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError("Failed to upsert document vectors.") from exc

    def _classification_filter(self, allowed_classifications: list[str]) -> qmodels.Filter:
        return qmodels.Filter(
            should=[
                qmodels.FieldCondition(
                    key="access_classification",
                    match=qmodels.MatchValue(value=value),
                )
                for value in allowed_classifications
            ],
        )

    def count_for_classifications(self, allowed_classifications: list[str]) -> int:
        if not allowed_classifications:
            return 0
        try:
            result = self._client.count(
                collection_name=self._settings.qdrant_collection,
                count_filter=self._classification_filter(allowed_classifications),
                exact=True,
            )
            return int(result.count)
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError("Failed to count vectors for access filters.") from exc

    def search_similar(
        self,
        query_vector: list[float],
        *,
        allowed_classifications: list[str],
        limit: int,
    ):
        if not allowed_classifications:
            return []
        try:
            response = self._client.query_points(
                collection_name=self._settings.qdrant_collection,
                query=query_vector,
                query_filter=self._classification_filter(allowed_classifications),
                limit=limit,
                with_payload=True,
            )
            return list(response.points or [])
        except Exception as exc:  # noqa: BLE001
            raise VectorStoreError("Vector search failed.") from exc