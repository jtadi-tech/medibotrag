"""Chunking from normalized content."""

from app.ingestion.chunking import chunk_normalized_content


def test_chunk_normalized_content_splits_long_paragraphs() -> None:
    normalized = {
        "blocks": [
            {
                "type": "paragraph",
                "text": "A" * 2500,
                "section_path": ["Intro"],
                "page_no": 1,
            },
        ],
        "tables": [],
    }
    chunks = chunk_normalized_content(normalized, chunk_size=1000, chunk_overlap=100)
    assert len(chunks) >= 2
    assert all(chunk.text for chunk in chunks)


def test_chunk_normalized_content_includes_table_rows() -> None:
    normalized = {
        "blocks": [],
        "tables": [
            {
                "caption": "Billing codes",
                "cells": [["A", "B"], ["1", "2"]],
                "page_no": 2,
            },
        ],
    }
    chunks = chunk_normalized_content(normalized, chunk_size=1000, chunk_overlap=0)
    assert len(chunks) == 1
    assert "Billing codes" in chunks[0].text
    assert "1" in chunks[0].text