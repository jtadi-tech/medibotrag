"""Hierarchical chunking from normalized Docling content."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class TextChunk:
    chunk_index: int
    text: str
    section_path: list[str]
    block_types: tuple[str, ...]
    page_no: int | None
    chunk_kind: str = "leaf"


def _split_text(text: str, *, chunk_size: int, chunk_overlap: int) -> list[str]:
    cleaned = text.strip()
    if not cleaned:
        return []
    if len(cleaned) <= chunk_size:
        return [cleaned]

    parts: list[str] = []
    start = 0
    while start < len(cleaned):
        end = min(start + chunk_size, len(cleaned))
        parts.append(cleaned[start:end].strip())
        if end >= len(cleaned):
            break
        start = max(0, end - chunk_overlap)
    return [part for part in parts if part]


def _section_key(section_path: list[str]) -> tuple[str, ...]:
    return tuple(section_path)


def _breadcrumb(section_path: list[str]) -> str:
    if not section_path:
        return ""
    return " > ".join(section_path)


def chunk_normalized_content(
    normalized: dict,
    *,
    chunk_size: int,
    chunk_overlap: int,
) -> list[TextChunk]:
    """Build hierarchical retrieval chunks (section-aware grouping, then size split)."""
    segments: list[tuple[str, list[str], str, int | None]] = []

    for block in normalized.get("blocks") or []:
        if not isinstance(block, dict):
            continue
        text = block.get("text")
        if not text or not str(text).strip():
            continue
        section_path = block.get("section_path") or []
        if not isinstance(section_path, list):
            section_path = []
        block_type = str(block.get("type") or "other")
        page_no = block.get("page_no")
        segments.append((str(text).strip(), [str(s) for s in section_path], block_type, page_no))

    for table in normalized.get("tables") or []:
        if not isinstance(table, dict):
            continue
        cells = table.get("cells") or []
        if not isinstance(cells, list):
            continue
        rows: list[str] = []
        for row in cells:
            if isinstance(row, list):
                rows.append(" | ".join(str(cell) for cell in row))
        if not rows:
            continue
        caption = table.get("caption")
        body = "\n".join(rows)
        table_text = f"{caption}\n{body}".strip() if caption else body
        if table_text:
            segments.append((table_text, ["table"], "table", table.get("page_no")))

    grouped: dict[tuple[str, ...], list[tuple[str, str, int | None]]] = {}
    for text, section_path, block_type, page_no in segments:
        grouped.setdefault(_section_key(section_path), []).append((text, block_type, page_no))

    chunks: list[TextChunk] = []
    chunk_index = 0
    for section_path_key, section_segments in grouped.items():
        section_path = list(section_path_key)
        breadcrumb = _breadcrumb(section_path)
        section_leaf_texts: list[str] = []
        section_page_no: int | None = None

        for text, block_type, page_no in section_segments:
            if section_page_no is None and page_no is not None:
                section_page_no = int(page_no)
            pieces = _split_text(text, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
            for piece in pieces:
                prefix = f"{breadcrumb}\n\n" if breadcrumb else ""
                chunk_text = f"{prefix}{piece}".strip()
                chunks.append(
                    TextChunk(
                        chunk_index=chunk_index,
                        text=chunk_text,
                        section_path=section_path,
                        block_types=(block_type,),
                        page_no=int(page_no) if page_no is not None else section_page_no,
                        chunk_kind="leaf",
                    ),
                )
                chunk_index += 1
                section_leaf_texts.append(chunk_text)

        if len(section_leaf_texts) > 1 and breadcrumb:
            preview = "\n".join(section_leaf_texts)[: min(chunk_size, 1200)]
            chunks.append(
                TextChunk(
                    chunk_index=chunk_index,
                    text=f"{breadcrumb}\n\n[Section summary]\n{preview}".strip(),
                    section_path=section_path,
                    block_types=("section",),
                    page_no=section_page_no,
                    chunk_kind="section",
                ),
            )
            chunk_index += 1

    return chunks