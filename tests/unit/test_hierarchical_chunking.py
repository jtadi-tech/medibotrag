"""Hierarchical chunking behavior."""

from app.ingestion.chunking import chunk_normalized_content


def test_section_summary_chunk_created_for_large_section() -> None:
    normalized = {
        "blocks": [
            {
                "type": "paragraph",
                "text": "A" * 1200,
                "section_path": ["ICU", "Airway"],
                "page_no": 1,
            },
            {
                "type": "paragraph",
                "text": "B" * 1200,
                "section_path": ["ICU", "Airway"],
                "page_no": 1,
            },
        ],
        "tables": [],
    }
    chunks = chunk_normalized_content(normalized, chunk_size=500, chunk_overlap=50)
    kinds = {chunk.chunk_kind for chunk in chunks}
    assert "leaf" in kinds
    assert "section" in kinds
    section_chunks = [chunk for chunk in chunks if chunk.chunk_kind == "section"]
    assert section_chunks[0].text.startswith("ICU > Airway")