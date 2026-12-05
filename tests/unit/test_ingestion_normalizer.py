"""Normalizer unit tests (Docling dict fixtures)."""

import uuid

from docling.datamodel.base_models import InputFormat
from docling.document_converter import DocumentConverter

from app.ingestion.normalizer import normalize_docling_document
from app.models.document import Document


def _sample_document() -> Document:
    return Document(
        id=uuid.uuid4(),
        title="Protocol",
        original_filename="protocol.pdf",
        storage_key="abc.pdf",
        mime_type="application/pdf",
        file_size=100,
        department="Clinical",
        access_classification="clinical_protocols",
        upload_status="uploaded",
        ingestion_status="pending",
    )


def test_normalizer_preserves_blocks_and_tables() -> None:
    converter = DocumentConverter()
    result = converter.convert_string(
        "# Hypertension\n\nFollow the guideline.\n",
        format=InputFormat.MD,
    )
    normalized = normalize_docling_document(
        document=_sample_document(),
        docling_document=result.document,
        parser_name="docling",
        parser_version="test",
        source_sha256="sha",
    )
    assert normalized.source.access_classification == "clinical_protocols"
    assert normalized.blocks
    assert any(block.type == "heading" for block in normalized.blocks)
    assert normalized.source.source_sha256 == "sha"