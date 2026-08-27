"""
SAARTHI Central API Router.

Aggregates all sub-routers under the /api prefix.
"""

from fastapi import APIRouter

from backend.api.health import router as health_router
from backend.api.auth_routes import router as auth_router
from backend.api.tasks import router as tasks_router
from backend.api.audit_routes import router as audit_router
from backend.api.models_routes import router as models_router
from backend.api.knowledge_routes import router as knowledge_router
from backend.api.artifacts import router as artifacts_router

api_router = APIRouter(prefix="/api")

# Mount sub-routers
api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(tasks_router)
api_router.include_router(audit_router)
api_router.include_router(models_router)
api_router.include_router(knowledge_router)
api_router.include_router(artifacts_router)
