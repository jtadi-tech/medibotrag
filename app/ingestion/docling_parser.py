"""Docling-backed document parsing."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from docling.datamodel.base_models import InputFormat
from docling.document_converter import DocumentConverter
from docling_core.types.doc import DoclingDocument

from app.services.document_storage import ALLOWED_EXTENSIONS

logger = logging.getLogger(__name__)

PARSER_NAME = "docling"


class DocumentParseError(Exception):
    """Raised when Docling cannot parse a document."""


@dataclass(frozen=True)
class ParseResult:
    docling_document: DoclingDocument
    parser_name: str
    parser_version: str | None


def get_parser_version() -> str | None:
    try:
        return version("docling")
    except PackageNotFoundError:
        return None


def _extension_for_path(path: Path) -> str:
    extension = path.suffix.lower()
    if extension not in ALLOWED_EXTENSIONS:
        raise DocumentParseError("Unsupported file format for ingestion.")
    return extension


class DoclingDocumentParser:
    """Parse local PDF/DOCX files with Docling."""

    def __init__(self, converter: DocumentConverter | None = None) -> None:
        self._converter = converter or DocumentConverter(
            allowed_formats=[InputFormat.PDF, InputFormat.DOCX],
        )

    def parse_file(self, path: Path) -> ParseResult:
        _extension_for_path(path)
        if not path.is_file():
            raise DocumentParseError("Original document file is missing.")

        try:
            result = self._converter.convert(str(path))
        except Exception as exc:  # noqa: BLE001 — mapped to safe failure
            logger.exception("Docling conversion failed for %s", path.name)
            raise DocumentParseError("Document parsing failed.") from exc

        if result.document is None:
            raise DocumentParseError("Document parsing produced no content.")

        return ParseResult(
            docling_document=result.document,
            parser_name=PARSER_NAME,
            parser_version=get_parser_version(),
        )