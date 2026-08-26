"""
SAARTHI Test Configuration & Shared Fixtures.

Provides:
- In-memory SQLite test database (shared via StaticPool)
- Test FastAPI client with proper DB isolation
- Pre-created test users (admin + regular)
- Auth token fixtures
"""

import os

# Set test environment before any app imports
os.environ["SAARTHI_DATABASE_URL"] = "sqlite://"
os.environ["SAARTHI_SECRET_KEY"] = "test-secret-key-not-for-production"
os.environ["SAARTHI_LOG_FORMAT"] = "console"
os.environ["SAARTHI_LOG_LEVEL"] = "WARNING"
os.environ["SAARTHI_ENVIRONMENT"] = "testing"

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.database import Base, get_db
from backend.auth.service import create_user
from backend.config import get_settings


# ──────────────────────────────────────────────
# Database Fixtures
# ──────────────────────────────────────────────

@pytest.fixture(scope="function")
def test_engine():
    """
    Create an in-memory SQLite engine for each test.

    Uses StaticPool to ensure all sessions share the same
    in-memory database (SQLite :memory: is per-connection by default).
    """
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        echo=False,
    )

    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    # Import all models so tables are registered with Base.metadata
    import backend.auth.models  # noqa: F401
    import backend.audit.models  # noqa: F401
    import backend.api.tasks  # noqa: F401

    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture(scope="function")
def _session_factory(test_engine):
    """Create a session factory bound to the test engine."""
    return sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=test_engine,
    )


@pytest.fixture(scope="function")
def test_db(_session_factory):
    """Provide a database session for testing."""
    session = _session_factory()
    try:
        yield session
    finally:
        session.close()


# ──────────────────────────────────────────────
# Application Fixtures
# ──────────────────────────────────────────────

@pytest.fixture(scope="function")
def app(_session_factory):
    """Create a test FastAPI application with test database."""
    # Clear cached settings so test env vars are picked up
    get_settings.cache_clear()

    from backend.main import app as saarthi_app

    # Override the database dependency to use the test engine
    def override_get_db():
        db = _session_factory()
        try:
            yield db
        finally:
            db.close()

    saarthi_app.dependency_overrides[get_db] = override_get_db
    yield saarthi_app

    # Clean up overrides
    saarthi_app.dependency_overrides.clear()
    get_settings.cache_clear()


@pytest.fixture(scope="function")
def client(app):
    """Create a test HTTP client."""
    with TestClient(app, raise_server_exceptions=False) as c:
        yield c


# ──────────────────────────────────────────────
# User Fixtures
# ──────────────────────────────────────────────

@pytest.fixture(scope="function")
def admin_user(test_db):
    """Create an admin user for testing."""
    return create_user(test_db, "admin", "admin-password", "ADMIN")


@pytest.fixture(scope="function")
def regular_user(test_db):
    """Create a regular user for testing."""
    return create_user(test_db, "testuser", "test-password", "USER")


# ──────────────────────────────────────────────
# Token Fixtures
# ──────────────────────────────────────────────

@pytest.fixture(scope="function")
def admin_token(client, admin_user):
    """Get a JWT token for the admin user."""
    response = client.post(
        "/api/auth/login",
        json={"username": "admin", "password": "admin-password"},
    )
    assert response.status_code == 200, f"Admin login failed: {response.text}"
    return response.json()["access_token"]


@pytest.fixture(scope="function")
def user_token(client, regular_user):
    """Get a JWT token for the regular user."""
    response = client.post(
        "/api/auth/login",
        json={"username": "testuser", "password": "test-password"},
    )
    assert response.status_code == 200, f"User login failed: {response.text}"
    return response.json()["access_token"]


def auth_header(token: str) -> dict:
    """Helper to create an Authorization header."""
    return {"Authorization": f"Bearer {token}"}
