import os
import uuid
import re
from typing import Optional
from sqlalchemy.orm import Session
from backend.config import get_settings
from backend.orchestrator.models import Artifact

class ArtifactManager:
    def __init__(self, db: Session):
        self.db = db
        self.settings = get_settings()
        self.base_dir = os.path.join(os.getcwd(), "storage", "tasks")
        os.makedirs(self.base_dir, exist_ok=True)

    def _sanitize_filename(self, filename: str) -> str:
        """Prevent path traversal and clean filename."""
        clean = re.sub(r'[^a-zA-Z0-9_\-\.]', '_', os.path.basename(filename))
        if not clean or clean.startswith('.'):
            clean = f"artifact_{uuid.uuid4().hex[:8]}"
        return clean

    def create_artifact(self, task_id: str, user_id: str, filename: str, content: bytes, file_type: str) -> Artifact:
        """Create and securely save an artifact."""
        safe_filename = self._sanitize_filename(filename)
        
        # Scope storage to task
        task_dir = os.path.join(self.base_dir, task_id, "workspace")
        os.makedirs(task_dir, exist_ok=True)
        
        # Verify it doesn't escape the dir
        file_path = os.path.abspath(os.path.join(task_dir, safe_filename))
        if not file_path.startswith(os.path.abspath(task_dir)):
            raise ValueError("Path traversal attempt detected.")
            
        # Write file
        with open(file_path, 'wb') as f:
            f.write(content)
            
        # Record in DB
        artifact = Artifact(
            task_id=task_id,
            user_id=user_id,
            filename=safe_filename,
            file_type=file_type,
            file_path=file_path
        )
        self.db.add(artifact)
        self.db.commit()
        self.db.refresh(artifact)
        
        return artifact

    def get_artifact(self, artifact_id: str, user_id: str) -> Optional[Artifact]:
        """Get artifact, verifying ownership."""
        return self.db.query(Artifact).filter(
            Artifact.id == artifact_id,
            Artifact.user_id == user_id
        ).first()

    def list_task_artifacts(self, task_id: str, user_id: str) -> list[Artifact]:
        """List artifacts for a task."""
        return self.db.query(Artifact).filter(
            Artifact.task_id == task_id,
            Artifact.user_id == user_id
        ).all()
