from typing import List, Optional, Dict
from pydantic import BaseModel
import structlog

logger = structlog.get_logger("saarthi.models.router")

class ModelProfile(BaseModel):
    model_name: str
    type: str # e.g. TEXT_REASONING, VISION, EMBEDDING, CODE
    capabilities: List[str]
    context_length: int
    local_only: bool
    description: str

# In a real enterprise system this would be fetched from a config or database.
# For SAARTHI MVP, we hardcode the known local models we are provisioning.
AVAILABLE_MODELS = [
    ModelProfile(
        model_name="qwen2.5:0.5b",
        type="TEXT_REASONING",
        capabilities=["text_generation", "planning", "summarization", "structured_output"],
        context_length=8192,
        local_only=True,
        description="Fast local LLM for general reasoning and planning."
    ),
    ModelProfile(
        model_name="llama3:8b",
        type="TEXT_REASONING",
        capabilities=["text_generation", "planning", "complex_reasoning", "structured_output"],
        context_length=8192,
        local_only=True,
        description="Stronger local LLM for complex tasks."
    ),
    ModelProfile(
        model_name="moondream",
        type="VISION",
        capabilities=["vision", "image_description"],
        context_length=2048,
        local_only=True,
        description="Small vision language model for extracting information from images."
    ),
    ModelProfile(
        model_name="nomic-embed-text",
        type="EMBEDDING",
        capabilities=["embedding", "retrieval"],
        context_length=8192,
        local_only=True,
        description="Text embedding model for RAG."
    )
]

class ModelRouter:
    """Routes requests to the most appropriate model based on required capabilities and input types."""
    
    def __init__(self):
        self.registry: Dict[str, ModelProfile] = {m.model_name: m for m in AVAILABLE_MODELS}
        
    def route(self, required_capability: str, requires_vision: bool = False, complexity: str = "low") -> Optional[str]:
        """
        Determines the best model name for a given task.
        """
        if requires_vision:
            # Find the first vision model
            for model in AVAILABLE_MODELS:
                if model.type == "VISION":
                    return model.model_name
            
        if required_capability == "embedding":
            for model in AVAILABLE_MODELS:
                if model.type == "EMBEDDING":
                    return model.model_name
                    
        # Otherwise, find a text model
        text_models = [m for m in AVAILABLE_MODELS if m.type == "TEXT_REASONING"]
        if not text_models:
            return None
            
        if complexity == "high":
            # Prefer llama3 if available (assuming it's running, for MVP we return it. 
            # In production we'd check Provider status).
            llama = next((m for m in text_models if "llama3" in m.model_name), None)
            if llama: return llama.model_name
            
        # Default to the first text model (qwen2.5:0.5b for MVP)
        return text_models[0].model_name
