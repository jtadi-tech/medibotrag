"""BM25 / full-text keyword search over document chunks (RBAC-filtered)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from sqlalchemy import Select, func, or_, select, text
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.models.document import Document
from app.models.document_chunk import DocumentChunk

_TOKEN_PATTERN = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]*")

# UK/US and common clinical spellings (lowercase tokens only).
_SPELLING_ALIASES: dict[str, tuple[str, ...]] = {
    "hemoglobin": ("haemoglobin",),
    "haemoglobin": ("hemoglobin",),
    "hematology": ("haematology",),
    "haematology": ("hematology",),
    "estrogen": ("oestrogen",),
    "oestrogen": ("estrogen",),
    "fetal": ("foetal",),
    "foetal": ("fetal",),
}


@dataclass(frozen=True)
class KeywordHit:
    chunk_id: str
    qdrant_point_id: str
    score: float
    document_title: str
    chunk_index: int
    access_classification: str
    department: str
    page_no: int | None
    text: str


def search_keyword_chunks(
    session: Session,
    *,
    query: str,
    allowed_classifications: list[str],
    limit: int,
    app_settings: Settings | None = None,
) -> list[KeywordHit]:
    if not allowed_classifications or not query.strip():
        return []

    bind = session.get_bind()
    dialect_name = bind.dialect.name if bind is not None else ""
    if dialect_name == "postgresql":
        return _search_postgres_fts(
            session,
            query=query,
            allowed_classifications=allowed_classifications,
            limit=limit,
        )
    return _search_rank_bm25(
        session,
        query=query,
        allowed_classifications=allowed_classifications,
        limit=limit,
    )


def _base_chunk_query(allowed_classifications: list[str]) -> Select:
    return (
        select(DocumentChunk, Document.title)
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(DocumentChunk.access_classification.in_(allowed_classifications))
    )


def _fts_query_strings(query: str) -> list[str]:
    """Alternate query strings so FTS can match UK/US spellings in chunk text."""
    stripped = query.strip()
    if not stripped:
        return []
    variants = [stripped]
    tokens = _tokenize(stripped)
    for index, token in enumerate(tokens):
        aliases = _SPELLING_ALIASES.get(token)
        if not aliases:
            continue
        for alias in aliases:
            alt_tokens = tokens.copy()
            alt_tokens[index] = alias
            variants.append(" ".join(alt_tokens))
    # Preserve order, drop duplicates.
    return list(dict.fromkeys(variants))


def _search_postgres_fts(
    session: Session,
    *,
    query: str,
    allowed_classifications: list[str],
    limit: int,
) -> list[KeywordHit]:
    query_strings = _fts_query_strings(query)
    if not query_strings:
        return []

    ts_queries = [func.plainto_tsquery("english", value) for value in query_strings]
    match_predicates = [DocumentChunk.search_vector.op("@@")(ts_query) for ts_query in ts_queries]
    rank_parts = [
        func.ts_rank_cd(DocumentChunk.search_vector, ts_query) for ts_query in ts_queries
    ]
    rank = func.greatest(*rank_parts).label("rank")
    rows = session.execute(
        select(DocumentChunk, Document.title, rank)
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(DocumentChunk.access_classification.in_(allowed_classifications))
        .where(or_(*match_predicates))
        .order_by(rank.desc())
        .limit(limit),
    ).all()

    hits: list[KeywordHit] = []
    for chunk, document_title, score in rows:
        hits.append(_to_hit(chunk, document_title, float(score or 0.0)))
    return hits


def _tokenize(value: str) -> list[str]:
    return [match.group(0).lower() for match in _TOKEN_PATTERN.finditer(value)]


def _token_variants(token: str) -> list[str]:
    """Small synonym hints for common medical phrasing (not full stemming)."""
    variants = [token]
    variants.extend(_SPELLING_ALIASES.get(token, ()))
    if token == "male":
        variants.extend(["males", "men", "man"])
    elif token == "female":
        variants.extend(["females", "women", "woman"])
    elif not token.endswith("s"):
        variants.append(f"{token}s")
    return variants


def has_lexical_overlap(query: str, text: str) -> bool:
    tokens = [token for token in _tokenize(query) if len(token) >= 3]
    if not tokens:
        return True
    lowered = text.lower()
    for token in tokens:
        for variant in _token_variants(token):
            if variant in lowered:
                return True
    return False


def _search_rank_bm25(
    session: Session,
    *,
    query: str,
    allowed_classifications: list[str],
    limit: int,
) -> list[KeywordHit]:
    try:
        from rank_bm25 import BM25Okapi
    except ImportError:
        return _search_like_fallback(
            session,
            query=query,
            allowed_classifications=allowed_classifications,
            limit=limit,
        )

    rows = session.execute(_base_chunk_query(allowed_classifications)).all()
    if not rows:
        return []

    corpus = [_tokenize(chunk.text) for chunk, _title in rows]
    if not any(corpus):
        return []

    bm25 = BM25Okapi(corpus)
    query_tokens = _tokenize(query)
    if not query_tokens:
        return []

    scores = bm25.get_scores(query_tokens)
    ranked = sorted(
        zip(scores, rows, strict=False),
        key=lambda item: float(item[0]),
        reverse=True,
    )[:limit]

    hits: list[KeywordHit] = []
    for score, (chunk, document_title) in ranked:
        if float(score) <= 0:
            continue
        hits.append(_to_hit(chunk, document_title, float(score)))
    return hits


def _search_like_fallback(
    session: Session,
    *,
    query: str,
    allowed_classifications: list[str],
    limit: int,
) -> list[KeywordHit]:
    pattern = f"%{query.strip()}%"
    rows = session.execute(
        _base_chunk_query(allowed_classifications)
        .where(DocumentChunk.text.ilike(pattern))
        .limit(limit),
    ).all()
    return [_to_hit(chunk, document_title, 1.0) for chunk, document_title in rows]


def _to_hit(chunk: DocumentChunk, document_title: str, score: float) -> KeywordHit:
    return KeywordHit(
        chunk_id=str(chunk.id),
        qdrant_point_id=chunk.qdrant_point_id,
        score=score,
        document_title=document_title,
        chunk_index=chunk.chunk_index,
        access_classification=chunk.access_classification,
        department=chunk.department,
        page_no=chunk.page_no,
        text=chunk.text,
    )


def refresh_chunk_search_vector(session: Session, chunk_id) -> None:
    """Update tsvector after chunk text changes (PostgreSQL only)."""
    bind = session.get_bind()
    if bind is None or bind.dialect.name != "postgresql":
        return
    session.execute(
        text(
            """
            UPDATE document_chunks
            SET search_vector = to_tsvector('english', coalesce(text, ''))
            WHERE id = :chunk_id
            """,
        ),
        {"chunk_id": chunk_id},
    )