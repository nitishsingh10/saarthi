import os
import structlog
from typing import Optional

from sqlalchemy.orm import Session
from fastapi import BackgroundTasks

from backend.orchestrator.models import AgentTask
from backend.orchestrator.planner import Planner
from backend.orchestrator.executor import Executor
from backend.audit.service import log_event
from backend.database import SessionLocal

logger = structlog.get_logger("saarthi.orchestrator.task_manager")


async def run_task_background(task_id: str, user_id: str):
    """
    Runs the full planner and execution loop in a background task.
    """
    # Create a new DB session for the background task
    db = SessionLocal()
    
    try:
        task = db.query(AgentTask).filter(AgentTask.id == task_id).first()
        if not task:
            logger.error("Task not found for background execution", task_id=task_id)
            return
            
        if task.status != "PENDING":
            logger.warning("Task is not PENDING", task_id=task_id, status=task.status)
            return
            
        task.status = "PLANNING"
        db.commit()
        
        log_event(
            db, action="PLANNING_STARTED", resource_type="task",
            user_id=user_id, resource_id=task.id, success=True
        )
        
        # Setup workspace first so planner knows what files are available
        workspace_dir = os.path.join(os.getcwd(), "storage", "tasks", str(task.id), "workspace")
        os.makedirs(workspace_dir, exist_ok=True)
        
        workspace_files = []
        if os.path.exists(workspace_dir):
            workspace_files = [f for f in os.listdir(workspace_dir) if os.path.isfile(os.path.join(workspace_dir, f))]
        
        # 1. Plan
        planner = Planner()
        try:
            # First, understand the task (extract goal, constraints)
            structured_task = await planner.understand_task(f"{task.title}\n{task.description or ''}", workspace_files)
            
            # Then generate the execution plan
            plan = await planner.generate_plan(structured_task)
            task.plan = plan.model_dump()
            db.commit()
            
            log_event(
                db, action="PLAN_CREATED", resource_type="task",
                user_id=user_id, resource_id=task.id, success=True
            )
        except Exception as e:
            logger.error("Planning failed", task_id=task.id, error=str(e))
            task.status = "FAILED"
            task.result = f"Planning failed: {e}"
            db.commit()
            log_event(
                db, action="PLANNING_FAILED", resource_type="task",
                user_id=user_id, resource_id=task.id, details={"error": str(e)}, success=False
            )
            return

        # 2. Execute
        executor = Executor(db, user_id, task, workspace_dir)
        await executor.run()
        
    except Exception as e:
        logger.error("Unhandled background task exception", task_id=task_id, error=str(e))
        task = db.query(AgentTask).filter(AgentTask.id == task_id).first()
        if task:
            task.status = "FAILED"
            task.result = f"Internal fatal error: {e}"
            db.commit()
    finally:
        db.close()


class TaskManager:
    """Entry point for task creation and lifecycle management."""
    
    def __init__(self, db: Session, user_id: str):
        self.db = db
        self.user_id = user_id
        
    def create_and_start_task(self, title: str, description: Optional[str], background_tasks: BackgroundTasks, document_ids: Optional[list[str]] = None) -> AgentTask:
        """Create a task and schedule it for execution."""
        task = AgentTask(
            user_id=self.user_id,
            title=title,
            description=description,
            status="PENDING"
        )
        self.db.add(task)
        self.db.commit()
        self.db.refresh(task)
        
        # Setup workspace and copy files
        import shutil
        from backend.knowledge.models import Document
        
        workspace_dir = os.path.join(os.getcwd(), "storage", "tasks", str(task.id), "workspace")
        os.makedirs(workspace_dir, exist_ok=True)
        
        if document_ids:
            for doc_id in document_ids:
                doc = self.db.query(Document).filter(
                    Document.id == doc_id, 
                    Document.owner_id == self.user_id
                ).first()
                
                if doc and doc.source_path and os.path.exists(doc.source_path):
                    # Copy the file to the workspace
                    target_path = os.path.join(workspace_dir, doc.filename)
                    shutil.copy2(doc.source_path, target_path)
                    logger.info("Copied file to workspace", task_id=task.id, filename=doc.filename)
        
        log_event(
            self.db, action="TASK_CREATED", resource_type="task",
            user_id=self.user_id, resource_id=task.id,
            details={"title": task.title}, success=True
        )
        
        # Schedule it
        background_tasks.add_task(run_task_background, task.id, self.user_id)
        
        return task
        
    def cancel_task(self, task_id: str) -> bool:
        """Cancel a pending or running task."""
        task = self.db.query(AgentTask).filter(
            AgentTask.id == task_id,
            AgentTask.user_id == self.user_id
        ).first()
        
        if not task:
            return False
            
        if task.status in ["COMPLETED", "FAILED", "CANCELLED"]:
            return False
            
        task.status = "CANCELLED"
        task.result = "Task was cancelled by user."
        self.db.commit()
        
        log_event(
            self.db, action="TASK_CANCELLED", resource_type="task",
            user_id=self.user_id, resource_id=task.id, success=True
        )
        
        return True
