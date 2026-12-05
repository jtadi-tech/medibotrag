"""Database configuration (no live connection)."""

from app.core.config import Settings


def test_database_url_defaults_to_local_compose_profile() -> None:
    settings = Settings(_env_file=None)
    assert settings.database_url.startswith("postgresql+psycopg://")
    assert settings.database_url.endswith("/medibot")