from datetime import datetime, timezone
import uuid

from sqlalchemy import Column, String, DateTime, ForeignKey, Integer, JSON
from sqlalchemy.orm import relationship

from backend.database import Base


class Document(Base):
    __tablename__ = "documents"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    filename = Column(String, nullable=False)
    file_type = Column(String, nullable=False)
    title = Column(String, nullable=True)
    document_hash = Column(String, nullable=False, unique=True, index=True)
    
    # Metadata
    page_count = Column(Integer, nullable=True)
    chunk_count = Column(Integer, default=0)
    
    # Status: QUEUED, PROCESSING, COMPLETED, FAILED
    status = Column(String, default="QUEUED")
    error_message = Column(String, nullable=True)
    
    # Storage
    source_path = Column(String, nullable=False)
    
    # Access Control
    owner_id = Column(String, ForeignKey("users.id"), nullable=False)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime(timezone=True), default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))
    
    # Relationships
    owner = relationship("User")
