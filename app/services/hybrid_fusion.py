"""Reciprocal rank fusion for dense + sparse retrieval lists."""

from __future__ import annotations

from dataclasses import dataclass, field

from app.services.keyword_search import KeywordHit


@dataclass
class FusedCandidate:
    key: str
    rrf_score: float = 0.0
    dense_rank: int | None = None
    sparse_rank: int | None = None
    dense_score: float | None = None
    sparse_score: float | None = None
    payload: dict = field(default_factory=dict)


def reciprocal_rank_fusion(
    *,
    dense_point_ids: list[str],
    dense_scores: list[float],
    sparse_hits: list[KeywordHit],
    rrf_k: int = 60,
) -> list[FusedCandidate]:
    fused: dict[str, FusedCandidate] = {}

    for rank, (point_id, score) in enumerate(zip(dense_point_ids, dense_scores, strict=False), start=1):
        candidate = fused.setdefault(point_id, FusedCandidate(key=point_id))
        candidate.dense_rank = rank
        candidate.dense_score = score
        candidate.rrf_score += 1.0 / (rrf_k + rank)

    for rank, hit in enumerate(sparse_hits, start=1):
        candidate = fused.setdefault(hit.qdrant_point_id, FusedCandidate(key=hit.qdrant_point_id))
        candidate.sparse_rank = rank
        candidate.sparse_score = hit.score
        candidate.rrf_score += 1.0 / (rrf_k + rank)
        candidate.payload.update(
            {
                "chunk_id": hit.chunk_id,
                "document_title": hit.document_title,
                "chunk_index": hit.chunk_index,
                "access_classification": hit.access_classification,
                "department": hit.department,
                "page_no": hit.page_no,
                "text": hit.text,
            },
        )

    return sorted(fused.values(), key=lambda item: item.rrf_score, reverse=True)