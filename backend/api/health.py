"""
SAARTHI Health & Status Endpoints.

Public health check and protected system status.
"""

import platform
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session
from sqlalchemy import text

from backend.config import get_settings
from backend.database import get_db
from backend.auth.models import User
from backend.auth.dependencies import get_current_user, require_role

router = APIRouter(tags=["health"])


class HealthResponse(BaseModel):
    """Public health check response."""
    status: str
    version: str
    server_time: str
    database: str
    external_api_enabled: bool
    components: dict[str, str]


class SystemStatusResponse(BaseModel):
    """Detailed system status (admin only)."""
    status: str
    version: str
    environment: str
    server_time: str
    server_host: str
    server_port: int
    database: str
    external_api_enabled: bool
    platform: str
    python_version: str
    components: dict[str, str]
    user_count: int


@router.get("/health", response_model=HealthResponse)
async def health_check(db: Session = Depends(get_db)):
    """
    Public health check endpoint.

    Returns the operational status of core components.
    No authentication required — used for monitoring and client connectivity checks.
    """
    settings = get_settings()

    # Test database connectivity
    db_status = "connected"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_status = "disconnected"

    return HealthResponse(
        status="healthy" if db_status == "connected" else "degraded",
        version=settings.version,
        server_time=datetime.now(timezone.utc).isoformat(),
        database=db_status,
        external_api_enabled=settings.external_api_enabled,
        components={
            "auth": "operational",
            "database": db_status,
            "audit": "operational",
            "models": "not_configured",
            "knowledge": "not_configured",
            "tools": "not_configured",
            "sandbox": "not_configured",
        },
    )


@router.get("/status", response_model=SystemStatusResponse)
async def system_status(
    current_user: Annotated[User, Depends(require_role("ADMIN"))],
    db: Session = Depends(get_db),
):
    """
    Detailed system status endpoint (admin only).

    Returns extended information about the running system
    for diagnostic and demonstration purposes.
    """
    settings = get_settings()

    # Test database
    db_status = "connected"
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        db_status = "disconnected"

    # Count users
    user_count = db.query(User).count()

    return SystemStatusResponse(
        status="healthy" if db_status == "connected" else "degraded",
        version=settings.version,
        environment=settings.environment,
        server_time=datetime.now(timezone.utc).isoformat(),
        server_host=settings.server_host,
        server_port=settings.server_port,
        database=db_status,
        external_api_enabled=settings.external_api_enabled,
        platform=platform.platform(),
        python_version=platform.python_version(),
        components={
            "auth": "operational",
            "database": db_status,
            "audit": "operational",
            "models": "not_configured",
            "knowledge": "not_configured",
            "tools": "not_configured",
            "sandbox": "not_configured",
        },
        user_count=user_count,
    )
