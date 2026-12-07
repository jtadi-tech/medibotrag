"""Map Docling output into MediBot normalized ingestion schema."""

from __future__ import annotations

from typing import Any, Literal

from docling_core.types.doc import DoclingDocument

from app.ingestion.schemas import ContentBlock, ContentTable, NormalizedDocument, SourceMetadata
from app.models.document import Document


def _label_for_text_item(item: dict[str, Any]) -> str:
    label = str(item.get("label") or item.get("type") or "other")
    return label.lower()


def _block_type(label: str) -> Literal["heading", "paragraph", "list_item", "table", "other"]:
    if "title" in label or "heading" in label or "section" in label:
        return "heading"
    if "list" in label:
        return "list_item"
    if "table" in label:
        return "table"
    if "paragraph" in label or "text" in label or "caption" in label:
        return "paragraph"
    return "other"


def _page_no(item: dict[str, Any]) -> int | None:
    prov = item.get("prov")
    if isinstance(prov, list) and prov:
        first = prov[0]
        if isinstance(first, dict) and first.get("page_no") is not None:
            return int(first["page_no"])
    return None


def _table_cells(table_item: dict[str, Any]) -> tuple[int | None, int | None, list[list[str]]]:
    data = table_item.get("data")
    if not isinstance(data, dict):
        return None, None, []
    grid = data.get("grid")
    if not isinstance(grid, list):
        return data.get("num_rows"), data.get("num_cols"), []

    rows: list[list[str]] = []
    for row in grid:
        if not isinstance(row, list):
            continue
        rows.append([str(cell.get("text", "")) if isinstance(cell, dict) else str(cell) for cell in row])
    return data.get("num_rows"), data.get("num_cols"), rows


def normalize_docling_document(
    *,
    document: Document,
    docling_document: DoclingDocument,
    parser_name: str,
    parser_version: str | None,
    source_sha256: str,
) -> NormalizedDocument:
    exported = docling_document.export_to_dict()
    texts = exported.get("texts") or []
    tables = exported.get("tables") or []

    blocks: list[ContentBlock] = []
    heading_stack: list[tuple[int, str]] = []
    for index, item in enumerate(texts):
        if not isinstance(item, dict):
            continue
        label = _label_for_text_item(item)
        text = item.get("text")
        if text is not None:
            text = str(text).strip()
        block_type = _block_type(label)
        level = int(item["level"]) if item.get("level") is not None else None
        if block_type == "heading" and text:
            heading_level = level if level is not None else len(heading_stack) + 1
            while heading_stack and heading_stack[-1][0] >= heading_level:
                heading_stack.pop()
            heading_stack.append((heading_level, text))
        section_path = [title for _, title in heading_stack]
        blocks.append(
            ContentBlock(
                block_id=f"text-{index}",
                type=block_type,
                text=text or None,
                level=level,
                page_no=_page_no(item),
                section_path=section_path,
                meta={"label": label},
            ),
        )

    content_tables: list[ContentTable] = []
    for index, item in enumerate(tables):
        if not isinstance(item, dict):
            continue
        n_rows, n_cols, cells = _table_cells(item)
        content_tables.append(
            ContentTable(
                table_id=f"table-{index}",
                caption=str(item.get("caption") or "") or None,
                page_no=_page_no(item),
                n_rows=int(n_rows) if n_rows is not None else None,
                n_cols=int(n_cols) if n_cols is not None else None,
                cells=cells,
            ),
        )

    return NormalizedDocument(
        source=SourceMetadata(
            document_id=str(document.id),
            title=document.title,
            original_filename=document.original_filename,
            storage_key=document.storage_key,
            mime_type=document.mime_type,
            department=document.department,
            access_classification=document.access_classification,
            source_sha256=source_sha256,
        ),
        parser_name=parser_name,
        parser_version=parser_version,
        blocks=blocks,
        tables=content_tables,
    )


def docling_to_storage_dict(docling_document: DoclingDocument) -> dict[str, Any]:
    return docling_document.export_to_dict()

