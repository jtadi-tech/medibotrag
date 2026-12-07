from typing import Literal

EmbeddingProviderName = Literal["openai", "deterministic"]
RerankerProviderName = Literal["deterministic", "cross_encoder"]
LlmProviderName = Literal["none", "ollama"]

from pydantic import computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "MediBot"
    app_env: str = "development"
    debug: bool = True
    host: str = "127.0.0.1"
    port: int = 8000
    chat_reply_delay_seconds: float = 1.5
    database_url: str = (
        "postgresql+psycopg://medibot:medibot@127.0.0.1:5432/medibot"
    )

    seed_dev_user_password: str = ""
    seed_dev_prune_extraneous: bool = True

    session_ttl_seconds: int = 60 * 60 * 24 * 14
    session_cookie_name: str = "medibot_session"
    csrf_cookie_name: str = "medibot_csrf"
    session_cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    document_upload_dir: str = "data/uploads"
    document_max_upload_bytes: int = 20 * 1024 * 1024

    ingestion_worker_enabled: bool = True
    ingestion_poll_interval_seconds: float = 2.0
    ingestion_stale_job_seconds: int = 900

    qdrant_url: str = "http://127.0.0.1:6333"
    qdrant_collection: str = "medibot_chunks"
    vector_indexing_enabled: bool = True
    chunk_size: int = 1000
    chunk_overlap: int = 150
    embedding_provider: EmbeddingProviderName = "deterministic"
    embedding_model: str = "text-embedding-3-small"
    embedding_dimensions: int = 384
    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    retrieval_top_k: int = 8
    retrieval_min_score: float = 0.2
    hybrid_rag_enabled: bool = True
    retrieval_dense_candidates: int = 40
    retrieval_sparse_candidates: int = 40
    retrieval_rrf_k: int = 60
    retrieval_rerank_candidates: int = 20
    reranker_provider: RerankerProviderName = "deterministic"
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L-6-v2"
    sql_rag_enabled: bool = True

    llm_provider: LlmProviderName = "none"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.2"
    llm_timeout_seconds: float = 120.0
    llm_temperature: float = 0.2

    @computed_field  # type: ignore[prop-decorator]
    @property
    def session_cookie_secure(self) -> bool:
        return self.app_env == "production"


settings = Settings()
