"""
SAARTHI Database Setup.

SQLAlchemy engine, session factory, and declarative base.
Uses SQLite for Milestone 1. The SQLAlchemy abstraction allows
switching to PostgreSQL by changing DATABASE_URL alone.
"""

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, DeclarativeBase

from backend.config import get_settings


class Base(DeclarativeBase):
    """Declarative base for all SAARTHI models."""
    pass


def _get_engine(database_url: str | None = None):
    """Create SQLAlchemy engine from config."""
    url = database_url or get_settings().database_url
    connect_args = {}

    # SQLite-specific: allow multi-threaded access
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False

    engine = create_engine(
        url,
        connect_args=connect_args,
        echo=get_settings().debug,
    )

    # Enable WAL mode for SQLite for better concurrent read performance
    if url.startswith("sqlite"):
        @event.listens_for(engine, "connect")
        def set_sqlite_pragma(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

    return engine


# Default engine and session factory
engine = _get_engine()
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """
    FastAPI dependency that provides a database session.
    Ensures the session is closed after the request.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """
    Create all tables defined by models that inherit from Base.
    Called during application startup.
    """
    # Import all models so they register with Base.metadata
    import backend.auth.models  # noqa: F401
    import backend.audit.models  # noqa: F401
    import backend.api.tasks  # noqa: F401
    import backend.knowledge.models  # noqa: F401
    import backend.orchestrator.models  # noqa: F401

    Base.metadata.create_all(bind=engine)


def create_test_engine(database_url: str = "sqlite:///"):
    """Create an in-memory SQLite engine for testing."""
    engine = create_engine(
        database_url,
        connect_args={"check_same_thread": False},
        echo=False,
    )

    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    return engine
