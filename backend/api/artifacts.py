from typing import Annotated
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from backend.database import get_db
from backend.auth.dependencies import get_current_user
from backend.auth.models import User
from backend.orchestrator.artifacts import ArtifactManager

router = APIRouter(prefix="/artifacts", tags=["artifacts"])

@router.get("/{artifact_id}/download")
async def download_artifact(
    artifact_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Download an artifact securely."""
    manager = ArtifactManager(db)
    artifact = manager.get_artifact(artifact_id, current_user.id)
    
    if not artifact:
        raise HTTPException(status_code=404, detail="Artifact not found or access denied")
        
    return FileResponse(
        path=artifact.file_path,
        filename=artifact.filename,
        media_type=artifact.file_type
    )
