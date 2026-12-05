"""PostgreSQL engine and session factory (not wired into routes until later phases)."""

from collections.abc import Generator

from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import settings

_engine: Engine | None = None
_SessionLocal: sessionmaker[Session] | None = None


def get_engine() -> Engine:
    """Return a process-wide engine (lazy singleton)."""
    global _engine, _SessionLocal
    if _engine is None:
        _engine = create_engine(
            settings.database_url,
            pool_pre_ping=True,
        )
        _SessionLocal = sessionmaker(bind=_engine, autocommit=False, autoflush=False)
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """Return the configured sessionmaker."""
    get_engine()
    assert _SessionLocal is not None
    return _SessionLocal


def get_db_session() -> Generator[Session, None, None]:
    """Yield a database session for scripts and future FastAPI dependencies."""
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()