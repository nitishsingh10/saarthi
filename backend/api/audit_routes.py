"""
SAARTHI Audit API Routes.

Admin-only endpoints for viewing audit logs.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from backend.auth.dependencies import require_role
from backend.auth.models import User
from backend.audit.schemas import AuditLogList, AuditLogResponse
from backend.audit.service import get_audit_logs
from backend.database import get_db

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("", response_model=AuditLogList)
async def list_audit_logs(
    current_user: Annotated[User, Depends(require_role("ADMIN"))],
    db: Session = Depends(get_db),
    user_id: str | None = Query(None, description="Filter by user ID"),
    action: str | None = Query(None, description="Filter by action type"),
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
):
    """
    List audit log entries (admin only).

    Supports filtering by user_id and action type.
    """
    logs, total = get_audit_logs(
        db,
        user_id=user_id,
        action=action,
        limit=limit,
        offset=offset,
    )

    return AuditLogList(
        total=total,
        items=[AuditLogResponse.model_validate(log) for log in logs],
    )
