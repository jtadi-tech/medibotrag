"""Grounded answer generation from retrieval results (local Ollama or off)."""

from __future__ import annotations

import logging

import httpx

from app.core.config import Settings
from app.schemas.retrieval import RetrievalMode, RetrievalOutcome, RetrievalQueryResponse

logger = logging.getLogger(__name__)

_SYSTEM_PROMPT = """You are MediBot, a hospital knowledge assistant for authorized staff.
Answer ONLY using the provided document excerpts.
If the excerpts do not contain enough information, say you cannot answer from the available sources.
Do not invent clinical facts, drug doses, or policies.
Keep answers concise and practical. Mention document titles when helpful.
This is decision support, not a substitute for clinical judgment or official policy."""


class LlmGenerationError(Exception):
    """Raised when the LLM provider fails."""


def format_answer_for_chat(
    response: RetrievalQueryResponse,
    *,
    app_settings: Settings,
) -> str:
    """Chat body: LLM synthesis for document hits, otherwise retrieval formatting."""
    from app.services.retrieval import format_chunks_for_chat

    if response.outcome != RetrievalOutcome.SUCCESS:
        return format_chunks_for_chat(response)
    if response.mode == RetrievalMode.SQL or not response.chunks:
        return format_chunks_for_chat(response)
    if app_settings.llm_provider == "none":
        return format_chunks_for_chat(response)

    try:
        return generate_grounded_answer(
            query=response.query,
            response=response,
            app_settings=app_settings,
        )
    except LlmGenerationError:
        logger.exception("LLM answer generation failed; using excerpt fallback")
        fallback = format_chunks_for_chat(response)
        return (
            f"{fallback}\n\n"
            "(Could not reach the local LLM. Showing retrieved excerpts only.)"
        )


def generate_grounded_answer(
    *,
    query: str,
    response: RetrievalQueryResponse,
    app_settings: Settings,
) -> str:
    context = _build_context_block(response)
    prompt = (
        f"User question:\n{query.strip()}\n\n"
        f"Authorized document excerpts:\n{context}\n\n"
        "Write a clear answer based only on these excerpts."
    )
    if app_settings.llm_provider == "ollama":
        return _generate_ollama(prompt, app_settings=app_settings)
    raise LlmGenerationError(f"Unsupported LLM provider: {app_settings.llm_provider}")


def _build_context_block(response: RetrievalQueryResponse) -> str:
    parts: list[str] = []
    for index, chunk in enumerate(response.chunks, start=1):
        section = ""
        if chunk.section_path:
            section = f" | Section: {' > '.join(chunk.section_path)}"
        parts.append(
            f"[{index}] Title: {chunk.document_title}{section}\n{chunk.text.strip()}",
        )
    return "\n\n".join(parts)


def _generate_ollama(prompt: str, *, app_settings: Settings) -> str:
    url = f"{app_settings.ollama_base_url.rstrip('/')}/api/chat"
    payload = {
        "model": app_settings.ollama_model,
        "messages": [
            {"role": "system", "content": _SYSTEM_PROMPT},
            {"role": "user", "content": prompt},
        ],
        "stream": False,
        "options": {"temperature": app_settings.llm_temperature},
    }
    try:
        with httpx.Client(timeout=app_settings.llm_timeout_seconds) as client:
            response = client.post(url, json=payload)
            response.raise_for_status()
            body = response.json()
    except httpx.HTTPError as exc:
        raise LlmGenerationError("Ollama request failed.") from exc

    message = body.get("message") or {}
    content = message.get("content")
    if not isinstance(content, str) or not content.strip():
        raise LlmGenerationError("Ollama returned an empty response.")
    return content.strip()