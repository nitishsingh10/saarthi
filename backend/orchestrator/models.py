import uuid
from datetime import datetime, timezone
from sqlalchemy import Column, String, DateTime, Text, ForeignKey, JSON
from sqlalchemy.orm import relationship

from backend.database import Base


class AgentTask(Base):
    """
    Task record for the Orchestrator.
    Status lifecycle: PENDING → PLANNING → RUNNING → COMPLETED / FAILED
    """
    __tablename__ = "tasks"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String(256), nullable=False)
    description = Column(Text, nullable=True)
    
    # Execution State
    status = Column(String(16), nullable=False, default="PENDING")
    
    # Store the plan steps as a JSON array
    plan = Column(JSON, nullable=True)
    
    # Store the task's working memory (outputs, retrieved context)
    working_memory = Column(JSON, default=list)
    
    # The final Markdown string output
    result = Column(Text, nullable=True)
    
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc), nullable=False)

    owner = relationship("User")

    def __repr__(self) -> str:
        return f"<AgentTask(id={self.id}, title={self.title}, status={self.status})>"

class Artifact(Base):
    """
    Artifact record for generated work-products (TXT, PDF, etc.)
    """
    __tablename__ = "artifacts"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    task_id = Column(String(36), ForeignKey("tasks.id"), nullable=False, index=True)
    user_id = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    
    filename = Column(String(256), nullable=False)
    file_type = Column(String(64), nullable=False)
    file_path = Column(String(1024), nullable=False)
    
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), nullable=False)
    
    task = relationship("AgentTask", backref="artifacts")
    owner = relationship("User")

    def __repr__(self) -> str:
        return f"<Artifact(id={self.id}, filename={self.filename})>"
