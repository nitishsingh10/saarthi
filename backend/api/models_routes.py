"""
SAARTHI Model API Routes.

Provides endpoints for inference and model status.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
import structlog
from pydantic import BaseModel

from backend.auth.dependencies import get_current_user
from backend.auth.models import User
from backend.models.manager import ModelManager, GenerationRequest, GenerationResponse, ModelStatus
from backend.models.service import get_model_manager

logger = structlog.get_logger("saarthi.api.models")
router = APIRouter(prefix="/models", tags=["models"])


class GenerateRequestAPI(BaseModel):
    """API-level generation request."""
    prompt: str
    system_prompt: str | None = None
    max_tokens: int | None = None
    temperature: float = 0.7


@router.get("/status", response_model=ModelStatus)
async def get_model_status(
    current_user: Annotated[User, Depends(get_current_user)],
    model_manager: Annotated[ModelManager, Depends(get_model_manager)],
):
    """
    Get the status and health of the configured local model.
    """
    try:
        return await model_manager.get_status()
    except Exception as e:
        logger.error("Failed to get model status", error=str(e))
        raise HTTPException(status_code=500, detail="Failed to get model status")


@router.post("/generate", response_model=GenerationResponse)
async def generate_text(
    request: GenerateRequestAPI,
    current_user: Annotated[User, Depends(get_current_user)],
    model_manager: Annotated[ModelManager, Depends(get_model_manager)],
):
    """
    Generate text using the configured local model.
    """
    request_id = str(uuid.uuid4())
    
    # Do not log the prompt contents to protect sensitive info,
    # but do log that a request occurred.
    await logger.ainfo(
        "Inference request received",
        request_id=request_id,
        user_id=current_user.id,
        prompt_length=len(request.prompt),
    )
    
    gen_request = GenerationRequest(
        prompt=request.prompt,
        system_prompt=request.system_prompt,
        max_tokens=request.max_tokens,
        temperature=request.temperature,
    )
    
    try:
        response = await model_manager.generate_text(gen_request)
        
        await logger.ainfo(
            "Inference request completed",
            request_id=request_id,
            user_id=current_user.id,
            latency_ms=response.latency_ms,
            usage=response.usage,
            model=response.model,
            provider=response.provider,
        )
        
        return response
        
    except Exception as e:
        await logger.aerror(
            "Inference request failed",
            request_id=request_id,
            user_id=current_user.id,
            error=str(e),
        )
        raise HTTPException(
            status_code=502, # Bad Gateway (failed to get response from upstream provider)
            detail=f"Model generation failed: {str(e)}"
        )
