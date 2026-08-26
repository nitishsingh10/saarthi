"""
SAARTHI Model Service.

Initializes the appropriate model provider based on configuration.
"""

import structlog

from backend.config import Settings, get_settings
from backend.models.manager import ModelManager, TextGenerationProvider
from backend.models.providers.ollama import OllamaProvider


logger = structlog.get_logger("saarthi.models")


def get_model_provider(settings: Settings) -> TextGenerationProvider:
    """Factory to create the configured model provider."""
    provider_name = settings.model_provider.lower()
    
    if provider_name == "ollama":
        return OllamaProvider(
            base_url=settings.model_host,
            model_name=settings.model_name,
            context_length=settings.model_context_length,
            timeout=settings.model_timeout_seconds,
        )
    else:
        # Easy to add vLLM, llama.cpp, etc. later
        raise ValueError(f"Unsupported model provider: {provider_name}")


# Global manager instance
_model_manager = None


def get_model_manager() -> ModelManager:
    """Dependency injection factory for the ModelManager."""
    global _model_manager
    if _model_manager is None:
        settings = get_settings()
        provider = get_model_provider(settings)
        _model_manager = ModelManager(provider)
        logger.info(
            "Model manager initialized",
            provider=settings.model_provider,
            model=settings.model_name
        )
    
    return _model_manager
