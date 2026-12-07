"""Grounded LLM answer formatting."""

from unittest.mock import MagicMock, patch

from app.core.config import Settings
from app.schemas.retrieval import (
    RetrievalMode,
    RetrievalOutcome,
    RetrievalQueryResponse,
    RetrievedChunk,
)
from app.services.llm_generation import format_answer_for_chat


def test_llm_disabled_returns_chunk_excerpts() -> None:
    response = RetrievalQueryResponse(
        outcome=RetrievalOutcome.SUCCESS,
        message="ok",
        query="hypertension",
        mode=RetrievalMode.DOCUMENT,
        chunks=[
            RetrievedChunk(
                document_id="1",
                document_title="Protocol",
                chunk_index=0,
                access_classification="clinical_protocols",
                department="Clinical",
                score=0.5,
                text="First-line hypertension guidance.",
            ),
        ],
    )
    settings = Settings(_env_file=None, llm_provider="none")
    body = format_answer_for_chat(response, app_settings=settings)
    assert "First-line hypertension guidance" in body


def test_ollama_success_replaces_excerpt_list() -> None:
    response = RetrievalQueryResponse(
        outcome=RetrievalOutcome.SUCCESS,
        message="ok",
        query="hypertension",
        mode=RetrievalMode.DOCUMENT,
        chunks=[
            RetrievedChunk(
                document_id="1",
                document_title="Protocol",
                chunk_index=0,
                access_classification="clinical_protocols",
                department="Clinical",
                score=0.5,
                text="Treat with lifestyle changes first.",
            ),
        ],
    )
    settings = Settings(_env_file=None, llm_provider="ollama", ollama_model="llama3.2")
    with patch("app.services.llm_generation._generate_ollama", return_value="Use lifestyle changes first."):
        body = format_answer_for_chat(response, app_settings=settings)
    assert body == "Use lifestyle changes first."