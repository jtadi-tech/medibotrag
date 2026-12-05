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


settings = Settings()
