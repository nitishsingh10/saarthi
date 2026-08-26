"""
SAARTHI Audit Pydantic Schemas.

Request/response models for audit log endpoints.
"""

from datetime import datetime
from pydantic import BaseModel


class AuditLogResponse(BaseModel):
    """Public audit log entry."""
    id: str
    timestamp: datetime
    user_id: str | None
    action: str
    resource_type: str
    resource_id: str | None
    details: str | None
    ip_address: str | None
    success: bool

    model_config = {"from_attributes": True}


class AuditLogList(BaseModel):
    """Paginated audit log list."""
    total: int
    items: list[AuditLogResponse]
