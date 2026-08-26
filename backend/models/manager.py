"""
SAARTHI Model Manager Abstractions.

Defines the core interfaces for interacting with local models.
"""

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class GenerationRequest(BaseModel):
    """A request to generate text or vision analysis."""
    prompt: str
    max_tokens: Optional[int] = None
    temperature: float = 0.7
    system_prompt: Optional[str] = None
    images: Optional[List[str]] = None
    model: Optional[str] = None
    response_format: Optional[str] = None


class GenerationResponse(BaseModel):
    """A response from a text or vision generation request."""
    text: str
    model: str
    provider: str
    usage: Dict[str, int] = {}
    latency_ms: Optional[float] = None



class ModelStatus(BaseModel):
    """Health and status information for a model."""
    name: str
    provider: str
    is_ready: bool
    context_length: int
    local_only: bool
    latency_ms: Optional[float] = None
    error: Optional[str] = None


class TextGenerationProvider(ABC):
    """Abstract interface for text generation models."""

    @abstractmethod
    async def generate_text(self, request: GenerationRequest) -> GenerationResponse:
        """Generate text from a prompt."""
        pass

    @abstractmethod
    async def get_status(self) -> ModelStatus:
        """Get the current status of the model provider."""
        pass

    @abstractmethod
    async def embed_batch(self, texts: list[str], model: str) -> list[list[float]]:
        """Generate embeddings for a list of texts."""
        pass


class ModelManager:
    """
    Central manager for model interactions.
    The rest of SAARTHI interacts with this manager, not specific providers.
    """

    def __init__(self, provider: TextGenerationProvider):
        self.provider = provider

    async def generate_text(self, request: GenerationRequest) -> GenerationResponse:
        """Generate text using the configured provider."""
        return await self.provider.generate_text(request)

    async def get_status(self) -> ModelStatus:
        """Get the status of the configured provider."""
        return await self.provider.get_status()

    async def embed_batch(self, texts: list[str], model: str) -> list[list[float]]:
        """Generate embeddings for a list of texts using the provider."""
        if not texts:
            return []
        return await self.provider.embed_batch(texts, model)

    async def embed_text(self, text: str, model: str) -> list[float]:
        """Generate an embedding for a single text."""
        result = await self.embed_batch([text], model)
        return result[0] if result else []
