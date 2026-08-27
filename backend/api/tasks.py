"""
SAARTHI Task Endpoints (Milestone 1 Stub).

Provides basic task CRUD for the foundation.
The actual planner/orchestrator integration comes in Milestone 4.
"""

import uuid
import logging
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, status, BackgroundTasks
from pydantic import BaseModel, Field
from sqlalchemy import String, DateTime, Text, ForeignKey
from sqlalchemy.orm import Mapped, mapped_column, Session

from backend.database import Base, get_db
from backend.auth.dependencies import get_current_user
from backend.auth.models import User
from backend.audit.service import log_event

logger = logging.getLogger("saarthi.tasks")

router = APIRouter(prefix="/tasks", tags=["tasks"])


# ──────────────────────────────────────────────
# Database Model
# ──────────────────────────────────────────────

from backend.orchestrator.models import AgentTask as Task


# ──────────────────────────────────────────────
# Pydantic Schemas
# ──────────────────────────────────────────────

class TaskCreate(BaseModel):
    """Request body for creating a task."""
    title: str = Field(..., min_length=1, max_length=256)
    description: str | None = None
    document_ids: list[str] = Field(default_factory=list)


class TaskResponse(BaseModel):
    """Task response."""
    id: str
    user_id: str
    title: str
    description: str | None
    status: str
    plan: list | dict | None
    result: str | None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TaskListResponse(BaseModel):
    """List of tasks."""
    total: int
    tasks: list[TaskResponse]


# ──────────────────────────────────────────────
# Endpoints
# ──────────────────────────────────────────────

@router.post("", response_model=TaskResponse, status_code=201)
async def create_task(
    body: TaskCreate,
    request: Request,
    background_tasks: BackgroundTasks,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    """Create a new task for the current user and start it in the background."""
    from backend.orchestrator.task_manager import TaskManager
    
    manager = TaskManager(db, current_user.id)
    task = manager.create_and_start_task(
        title=body.title, 
        description=body.description,
        document_ids=body.document_ids,
        background_tasks=background_tasks
    )

    logger.info(f"AGENT TASK CREATED: '{task.title}' by user '{current_user.username}'")

    return TaskResponse.model_validate(task)


@router.get("", response_model=TaskListResponse)
async def list_tasks(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    """List all tasks for the current user."""
    query = db.query(Task).filter(Task.user_id == current_user.id)

    # Admin can see all tasks
    if current_user.role == "ADMIN":
        query = db.query(Task)

    total = query.count()
    tasks = query.order_by(Task.created_at.desc()).all()

    return TaskListResponse(
        total=total,
        tasks=[TaskResponse.model_validate(t) for t in tasks],
    )


@router.get("/{task_id}", response_model=TaskResponse)
async def get_task(
    task_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    """Get a specific task by ID."""
    task = db.query(Task).filter(Task.id == task_id).first()

    if task is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Task not found",
        )

    # Users can only see their own tasks; admins can see all
    if task.user_id != current_user.id and current_user.role != "ADMIN":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Access denied",
        )

    return TaskResponse.model_validate(task)

import os
from fastapi.responses import FileResponse

@router.get("/{task_id}/workspace")
async def list_workspace_files(
    task_id: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    """List artifacts generated in the task workspace."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
        
    if task.user_id != current_user.id and current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Access denied")
        
    workspace_dir = os.path.join(os.getcwd(), "storage", "tasks", str(task.id), "workspace")
    if not os.path.exists(workspace_dir):
        return {"files": []}
        
    files = []
    for f in os.listdir(workspace_dir):
        if os.path.isfile(os.path.join(workspace_dir, f)) and not f.startswith("."):
            files.append(f)
            
    return {"files": files}

@router.get("/{task_id}/workspace/{filename}")
async def get_workspace_file(
    task_id: str,
    filename: str,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Session = Depends(get_db),
):
    """Download an artifact from the task workspace."""
    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Task not found")
        
    if task.user_id != current_user.id and current_user.role != "ADMIN":
        raise HTTPException(status_code=403, detail="Access denied")
        
    workspace_dir = os.path.join(os.getcwd(), "storage", "tasks", str(task.id), "workspace")
    file_path = os.path.join(workspace_dir, filename)
    
    # Secure path traversal check
    if not os.path.abspath(file_path).startswith(os.path.abspath(workspace_dir)):
        raise HTTPException(status_code=403, detail="Invalid path")
        
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="File not found")
        
    return FileResponse(file_path, filename=filename)
