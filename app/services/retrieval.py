"""Advanced RBAC retrieval: SQL RAG routing + hybrid dense/BM25 + reranking."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authorization.policy import KNOWN_ROLES
from app.core import config
from app.core.config import Settings
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.schemas.retrieval import (
    RetrievalMode,
    RetrievalOutcome,
    RetrievalQueryResponse,
    RetrievedChunk,
)
from app.schemas.user_context import UserContext
from app.services.access_policy import accessible_collections
from app.services.embeddings import EmbeddingError, build_embedding_provider
from app.services.hybrid_fusion import FusedCandidate, reciprocal_rank_fusion
from app.services.keyword_search import has_lexical_overlap, search_keyword_chunks
from app.services.reranker import RerankInput, RerankScore, build_reranker
from app.services.sql_rag import try_sql_rag_query
from app.services.vector_store import QdrantVectorStore, VectorStoreError

logger = logging.getLogger(__name__)

_OUTCOME_MESSAGES: dict[RetrievalOutcome, str] = {
    RetrievalOutcome.QUERY_EMPTY: "Enter a question or keywords to search your authorized documents.",
    RetrievalOutcome.NO_COLLECTION_ACCESS: (
        "Your role does not have access to any document collections. "
        "You cannot search clinical or policy content until an administrator grants access."
    ),
    RetrievalOutcome.NO_INDEXED_CONTENT: (
        "There are no indexed documents available for your role yet. "
        "An administrator may need to upload documents and run ingestion."
    ),
    RetrievalOutcome.NO_MATCHES: (
        "No relevant content was found for your question in the documents you are allowed to access."
    ),
    RetrievalOutcome.RETRIEVAL_UNAVAILABLE: (
        "Document search is temporarily unavailable. Please try again later."
    ),
    RetrievalOutcome.SUCCESS: "Retrieved matching document sections.",
}


@dataclass(frozen=True)
class RetrievalResult:
    response: RetrievalQueryResponse


def retrieve_chunks_for_user(
    session: Session,
    *,
    user: UserContext,
    query: str,
    app_settings: Settings | None = None,
    vector_store: QdrantVectorStore | None = None,
    embedding_provider=None,
) -> RetrievalResult:
    cfg = app_settings or config.settings
    normalized_query = query.strip()

    if not normalized_query:
        return RetrievalResult(_response(RetrievalOutcome.QUERY_EMPTY, query=normalized_query))

    if user.role not in KNOWN_ROLES:
        return RetrievalResult(
            _response(RetrievalOutcome.NO_COLLECTION_ACCESS, query=normalized_query),
        )

    sql_response = try_sql_rag_query(session, user=user, query=normalized_query, app_settings=cfg)
    if sql_response is not None:
        return RetrievalResult(sql_response)

    allowed = accessible_collections(session, user.role)
    allowed_values = sorted(collection.value for collection in allowed)
    if not allowed:
        return RetrievalResult(
            _response(RetrievalOutcome.NO_COLLECTION_ACCESS, query=normalized_query),
        )

    try:
        store = vector_store or QdrantVectorStore(cfg)
    except VectorStoreError:
        logger.exception("Qdrant client setup failed during retrieval")
        return RetrievalResult(
            _response(
                RetrievalOutcome.RETRIEVAL_UNAVAILABLE,
                query=normalized_query,
                accessible_collections=allowed_values,
            ),
        )

    has_dense = False
    try:
        has_dense = store.count_for_classifications(allowed_values) > 0
    except VectorStoreError:
        logger.exception("Qdrant count failed during retrieval")
        if not cfg.hybrid_rag_enabled:
            return RetrievalResult(
                _response(
                    RetrievalOutcome.RETRIEVAL_UNAVAILABLE,
                    query=normalized_query,
                    accessible_collections=allowed_values,
                ),
            )

    sparse_hits = (
        search_keyword_chunks(
            session,
            query=normalized_query,
            allowed_classifications=allowed_values,
            limit=cfg.retrieval_sparse_candidates,
        )
        if cfg.hybrid_rag_enabled
        else []
    )

    if not has_dense and not sparse_hits:
        return RetrievalResult(
            _response(
                RetrievalOutcome.NO_INDEXED_CONTENT,
                query=normalized_query,
                accessible_collections=allowed_values,
            ),
        )

    dense_point_ids: list[str] = []
    dense_scores: list[float] = []
    if has_dense:
        embedder = embedding_provider or build_embedding_provider(cfg)
        try:
            query_vector = embedder.embed_texts([normalized_query])[0]
        except EmbeddingError:
            logger.exception("Query embedding failed")
            if not sparse_hits:
                return RetrievalResult(
                    _response(
                        RetrievalOutcome.RETRIEVAL_UNAVAILABLE,
                        query=normalized_query,
                        accessible_collections=allowed_values,
                    ),
                )
        else:
            try:
                raw_hits = store.search_similar(
                    query_vector,
                    allowed_classifications=allowed_values,
                    limit=cfg.retrieval_dense_candidates,
                )
                for hit in raw_hits:
                    dense_point_ids.append(str(hit.id))
                    dense_scores.append(float(hit.score or 0.0))
            except VectorStoreError:
                logger.exception("Qdrant search failed during retrieval")
                if not sparse_hits:
                    return RetrievalResult(
                        _response(
                            RetrievalOutcome.RETRIEVAL_UNAVAILABLE,
                            query=normalized_query,
                            accessible_collections=allowed_values,
                        ),
                    )

    if cfg.hybrid_rag_enabled:
        fused = reciprocal_rank_fusion(
            dense_point_ids=dense_point_ids,
            dense_scores=dense_scores,
            sparse_hits=sparse_hits,
            rrf_k=cfg.retrieval_rrf_k,
        )[: cfg.retrieval_rerank_candidates]
    else:
        fused = [
            FusedCandidate(key=point_id, rrf_score=score, dense_score=score, dense_rank=index)
            for index, (point_id, score) in enumerate(
                zip(dense_point_ids, dense_scores, strict=False),
                start=1,
            )
        ]

    if not fused:
        return RetrievalResult(
            _response(
                RetrievalOutcome.NO_MATCHES,
                query=normalized_query,
                accessible_collections=allowed_values,
            ),
        )

    sparse_sourced_ids = {item.key for item in fused if item.sparse_rank is not None}
    candidate_map = _load_candidates(session, [item.key for item in fused])
    rerank_inputs: list[RerankInput] = []
    for item in fused:
        candidate = candidate_map.get(item.key)
        if candidate is None:
            continue
        rerank_inputs.append(
            RerankInput(query=normalized_query, text=candidate.text, point_id=item.key),
        )

    if not rerank_inputs:
        return RetrievalResult(
            _response(
                RetrievalOutcome.NO_MATCHES,
                query=normalized_query,
                accessible_collections=allowed_values,
            ),
        )

    reranker = build_reranker(cfg)
    try:
        ranked = reranker.rerank(normalized_query, rerank_inputs)
    except Exception:
        logger.exception("Reranking failed; falling back to fusion order")
        ranked = [
            RerankScore(point_id=item.point_id, score=float(len(rerank_inputs) - index))
            for index, item in enumerate(rerank_inputs)
        ]

    chunks: list[RetrievedChunk] = []
    for score_row in ranked:
        if len(chunks) >= cfg.retrieval_top_k:
            break
        if cfg.reranker_provider == "cross_encoder" and score_row.score < cfg.retrieval_min_score:
            continue
        candidate = candidate_map.get(score_row.point_id)
        if candidate is None:
            continue
        keyword_match = score_row.point_id in sparse_sourced_ids or has_lexical_overlap(
            normalized_query,
            candidate.text,
        )
        if not keyword_match:
            continue
        chunks.append(candidate.to_retrieved_chunk(score_row.score))

    if not chunks:
        return RetrievalResult(
            _response(
                RetrievalOutcome.NO_MATCHES,
                query=normalized_query,
                accessible_collections=allowed_values,
            ),
        )

    return RetrievalResult(
        RetrievalQueryResponse(
            outcome=RetrievalOutcome.SUCCESS,
            message=_OUTCOME_MESSAGES[RetrievalOutcome.SUCCESS],
            query=normalized_query,
            mode=RetrievalMode.DOCUMENT,
            chunks=chunks,
            accessible_collections=allowed_values,
        ),
    )


@dataclass
class _CandidateRow:
    point_id: str
    document_id: str
    document_title: str
    chunk_index: int
    access_classification: str
    department: str
    page_no: int | None
    text: str
    section_path: list[str]
    chunk_kind: str

    def to_retrieved_chunk(self, score: float) -> RetrievedChunk:
        return RetrievedChunk(
            document_id=self.document_id,
            document_title=self.document_title,
            chunk_index=self.chunk_index,
            access_classification=self.access_classification,
            department=self.department,
            page_no=self.page_no,
            score=score,
            text=self.text,
            section_path=self.section_path,
            chunk_kind=self.chunk_kind,
        )


def _load_candidates(session: Session, point_ids: list[str]) -> dict[str, _CandidateRow]:
    if not point_ids:
        return {}
    rows = session.execute(
        select(DocumentChunk, Document.title, Document.id)
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(DocumentChunk.qdrant_point_id.in_(point_ids)),
    ).all()
    result: dict[str, _CandidateRow] = {}
    for chunk, title, document_id in rows:
        section_path = chunk.section_path if isinstance(chunk.section_path, list) else []
        result[chunk.qdrant_point_id] = _CandidateRow(
            point_id=chunk.qdrant_point_id,
            document_id=str(document_id),
            document_title=title,
            chunk_index=chunk.chunk_index,
            access_classification=chunk.access_classification,
            department=chunk.department,
            page_no=chunk.page_no,
            text=chunk.text,
            section_path=[str(value) for value in section_path],
            chunk_kind=chunk.chunk_kind,
        )
    return result


def format_chunks_for_chat(response: RetrievalQueryResponse) -> str:
    """Plain-text assistant body from a retrieval response (no LLM)."""
    if response.outcome != RetrievalOutcome.SUCCESS:
        return response.message
    if response.mode == RetrievalMode.SQL and response.sql_result is not None:
        return _format_sql_result(response)
    lines = [response.message, ""]
    for index, chunk in enumerate(response.chunks, start=1):
        section = ""
        if chunk.section_path:
            section = f" — {' > '.join(chunk.section_path)}"
        header = (
            f"{index}. {chunk.document_title}{section} "
            f"({chunk.access_classification.replace('_', ' ')}, score {chunk.score:.3f})"
        )
        lines.append(header)
        lines.append(chunk.text.strip())
        lines.append("")
    return "\n".join(lines).strip()


def _format_sql_result(response: RetrievalQueryResponse) -> str:
    sql_result = response.sql_result
    if sql_result is None:
        return response.message
    lines = [response.message, "", sql_result.report_title, ""]
    if not sql_result.rows:
        lines.append("(No rows)")
        return "\n".join(lines)
    header = " | ".join(sql_result.columns)
    lines.append(header)
    lines.append("-" * len(header))
    for row in sql_result.rows:
        lines.append(" | ".join(row))
    return "\n".join(lines).strip()


def _response(
    outcome: RetrievalOutcome,
    *,
    query: str,
    accessible_collections: list[str] | None = None,
    chunks: list[RetrievedChunk] | None = None,
) -> RetrievalQueryResponse:
    return RetrievalQueryResponse(
        outcome=outcome,
        message=_OUTCOME_MESSAGES[outcome],
        query=query,
        mode=RetrievalMode.DOCUMENT,
        chunks=chunks or [],
        accessible_collections=accessible_collections or [],
    )