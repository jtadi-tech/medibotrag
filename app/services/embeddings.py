"""Text embedding providers."""

from __future__ import annotations

import hashlib
import math
from typing import Protocol

import httpx

from app.core.config import Settings


class EmbeddingError(Exception):
    """Raised when embedding generation fails."""


class EmbeddingProvider(Protocol):
    def embed_texts(self, texts: list[str]) -> list[list[float]]: ...


class OpenAIEmbeddingProvider:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        api_key = self._settings.openai_api_key.strip()
        if not api_key:
            raise EmbeddingError("OPENAI_API_KEY is not configured.")

        vectors: list[list[float]] = []
        batch_size = 64
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self._settings.openai_base_url.rstrip('/')}/embeddings"

        try:
            with httpx.Client(timeout=60.0) as client:
                for start in range(0, len(texts), batch_size):
                    batch = texts[start : start + batch_size]
                    response = client.post(
                        url,
                        headers=headers,
                        json={
                            "model": self._settings.embedding_model,
                            "input": batch,
                        },
                    )
                    response.raise_for_status()
                    payload = response.json()
                    data = payload.get("data") or []
                    data.sort(key=lambda item: item.get("index", 0))
                    for item in data:
                        embedding = item.get("embedding")
                        if not isinstance(embedding, list):
                            raise EmbeddingError("Invalid embedding response.")
                        vectors.append([float(value) for value in embedding])
        except httpx.HTTPError as exc:
            raise EmbeddingError("Embedding service request failed.") from exc

        if len(vectors) != len(texts):
            raise EmbeddingError("Embedding service returned an unexpected result size.")
        return vectors


class DeterministicEmbeddingProvider:
    """Test/dev fallback: hash-derived unit vectors (no external API)."""

    def __init__(self, dimensions: int) -> None:
        self._dimensions = dimensions

    def embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [_hash_to_vector(text, self._dimensions) for text in texts]


def _hash_to_vector(text: str, dimensions: int) -> list[float]:
    seed = hashlib.sha256(text.encode("utf-8")).digest()
    values: list[float] = []
    while len(values) < dimensions:
        for index in range(0, len(seed), 4):
            chunk = seed[index : index + 4]
            if len(chunk) < 4:
                break
            number = int.from_bytes(chunk, "big", signed=False)
            values.append((number % 10_000) / 10_000.0 - 0.5)
            if len(values) >= dimensions:
                break
        seed = hashlib.sha256(seed).digest()

    norm = math.sqrt(sum(value * value for value in values)) or 1.0
    return [value / norm for value in values]


def build_embedding_provider(settings: Settings) -> EmbeddingProvider:
    if settings.embedding_provider == "openai":
        return OpenAIEmbeddingProvider(settings)
    if settings.embedding_provider == "deterministic":
        return DeterministicEmbeddingProvider(settings.embedding_dimensions)
    raise EmbeddingError(f"Unsupported embedding provider: {settings.embedding_provider}")