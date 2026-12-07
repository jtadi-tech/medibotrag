"""Cross-encoder reranking for hybrid retrieval candidates."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Protocol

from app.core.config import Settings

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RerankInput:
    query: str
    text: str
    point_id: str


@dataclass(frozen=True)
class RerankScore:
    point_id: str
    score: float


class Reranker(Protocol):
    def rerank(self, query: str, candidates: list[RerankInput]) -> list[RerankScore]: ...


class DeterministicReranker:
    """Preserves incoming candidate order with synthetic descending scores."""

    def rerank(self, query: str, candidates: list[RerankInput]) -> list[RerankScore]:
        del query
        total = len(candidates)
        return [
            RerankScore(point_id=candidate.point_id, score=float(total - index))
            for index, candidate in enumerate(candidates)
        ]


class CrossEncoderReranker:
    """Local cross-encoder model (sentence-transformers)."""

    def __init__(self, model_name: str) -> None:
        self._model_name = model_name
        self._model = None

    def _ensure_model(self):
        if self._model is not None:
            return self._model
        try:
            from sentence_transformers import CrossEncoder
        except ImportError as exc:
            raise RuntimeError(
                "sentence-transformers is required for cross-encoder reranking.",
            ) from exc
        self._model = CrossEncoder(self._model_name)
        return self._model

    def rerank(self, query: str, candidates: list[RerankInput]) -> list[RerankScore]:
        if not candidates:
            return []
        model = self._ensure_model()
        pairs = [[query, candidate.text] for candidate in candidates]
        scores = model.predict(pairs)
        ranked = sorted(
            zip(candidates, scores, strict=False),
            key=lambda item: float(item[1]),
            reverse=True,
        )
        return [RerankScore(point_id=item.point_id, score=float(score)) for item, score in ranked]


def build_reranker(settings: Settings) -> Reranker:
    if settings.reranker_provider == "cross_encoder":
        return CrossEncoderReranker(settings.reranker_model)
    return DeterministicReranker()