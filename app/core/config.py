from typing import Literal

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

    seed_dev_user_email: str = "maya.chen@medibot.local"
    seed_dev_user_password: str = ""
    seed_dev_user_full_name: str = "Dr. Maya Chen"
    seed_dev_user_role: str = "doctor"
    seed_dev_user_department: str = "Clinical"
    seed_dev_user_initials: str = "MC"

    session_ttl_seconds: int = 60 * 60 * 24 * 14
    session_cookie_name: str = "medibot_session"
    csrf_cookie_name: str = "medibot_csrf"
    session_cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def session_cookie_secure(self) -> bool:
        return self.app_env == "production"


settings = Settings()
