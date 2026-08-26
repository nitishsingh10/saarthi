"""
SAARTHI Audit Service.

Provides audit logging functionality for all system events.
Every meaningful action is recorded for provenance and accountability.
"""

import json
import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from backend.audit.models import AuditLog

logger = logging.getLogger("saarthi.audit")


def log_event(
    db: Session,
    action: str,
    resource_type: str,
    user_id: str | None = None,
    resource_id: str | None = None,
    details: dict | None = None,
    ip_address: str | None = None,
    success: bool = True,
) -> AuditLog:
    """
    Record an audit event.

    Args:
        db: Database session
        action: Event type (e.g., "USER_LOGIN", "TASK_CREATED")
        resource_type: Category (e.g., "auth", "task", "model")
        user_id: ID of the user who triggered the event
        resource_id: ID of the affected resource
        details: Additional structured data about the event
        ip_address: Client IP address
        success: Whether the action succeeded

    Returns:
        The created AuditLog record
    """
    details_json = json.dumps(details) if details else None

    entry = AuditLog(
        timestamp=datetime.now(timezone.utc),
        user_id=user_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        details=details_json,
        ip_address=ip_address,
        success=success,
    )

    db.add(entry)
    db.commit()
    db.refresh(entry)

    # Also emit a structured log for terminal observability
    log_data = {
        "audit_id": entry.id,
        "action": action,
        "resource_type": resource_type,
        "user_id": user_id,
        "success": success,
    }
    if success:
        logger.info(f"AUDIT: {action}", extra=log_data)
    else:
        logger.warning(f"AUDIT: {action} (FAILED)", extra=log_data)

    return entry


def get_audit_logs(
    db: Session,
    user_id: str | None = None,
    action: str | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[AuditLog], int]:
    """
    Query audit logs with optional filters.

    Returns (logs, total_count).
    """
    query = db.query(AuditLog)

    if user_id:
        query = query.filter(AuditLog.user_id == user_id)
    if action:
        query = query.filter(AuditLog.action == action)

    total = query.count()
    logs = query.order_by(AuditLog.timestamp.desc()).offset(offset).limit(limit).all()

    return logs, total
