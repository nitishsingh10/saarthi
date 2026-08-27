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


def get_system_components_status() -> dict[str, str]:
    settings = get_settings()
    
    # Models
    models_status = "operational"
    try:
        from backend.models.service import get_model_manager
        manager = get_model_manager()
        if manager.provider is None:
            models_status = "NOT CONFIGURED - provider is None"
        else:
            import requests
            res = requests.get(f"{settings.model_host}/api/tags", timeout=2)
            if res.status_code != 200:
                models_status = "NOT CONFIGURED - Ollama API unreachable"
    except Exception as e:
        models_status = f"NOT CONFIGURED - {str(e)}"
        
    # Knowledge
    knowledge_status = "operational"
    try:
        from backend.knowledge.vector_store import get_vector_store
        store = get_vector_store()
        store.client.heartbeat()
    except Exception as e:
        knowledge_status = f"NOT CONFIGURED - {str(e)}"
        
    # Tools
    tools_status = "operational"
    try:
        from backend.orchestrator.tools.registry import registry
        tools = registry.get_all_tools()
        if len(tools) == 0:
            tools_status = "NOT CONFIGURED - 0 tools registered"
        else:
            tools_status = f"operational ({len(tools)} tools)"
    except Exception as e:
        tools_status = f"NOT CONFIGURED - {str(e)}"
        
    # Sandbox
    sandbox_status = "operational"
    try:
        from backend.orchestrator.sandbox.executor import PythonSandbox
        import tempfile
        with tempfile.TemporaryDirectory() as tmpdir:
            sandbox = PythonSandbox(tmpdir)
            res = sandbox.execute("print(1)")
            if res.get("status") != "success":
                sandbox_status = f"NOT CONFIGURED - Sandbox failed: {res.get('error')}"
    except Exception as e:
        sandbox_status = f"NOT CONFIGURED - {str(e)}"
        
    return {
        "auth": "operational",
        "audit": "operational",
        "models": models_status,
        "knowledge": knowledge_status,
        "tools": tools_status,
        "sandbox": sandbox_status,
    }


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

    components = get_system_components_status()
    components["database"] = db_status

    return HealthResponse(
        status="healthy" if db_status == "connected" else "degraded",
        version=settings.version,
        server_time=datetime.now(timezone.utc).isoformat(),
        database=db_status,
        external_api_enabled=settings.external_api_enabled,
        components=components,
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

    components = get_system_components_status()
    components["database"] = db_status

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
        components=components,
        user_count=user_count,
    )
