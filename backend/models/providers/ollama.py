"""
SAARTHI Ollama Provider.

Implements the TextGenerationProvider interface for the Ollama runtime.
"""

import time
import httpx
from typing import Optional

from backend.models.manager import (
    TextGenerationProvider,
    GenerationRequest,
    GenerationResponse,
    ModelStatus,
)


class OllamaProvider(TextGenerationProvider):
    """Provider implementation for local Ollama instances."""

    def __init__(
        self,
        base_url: str,
        model_name: str,
        context_length: int,
        timeout: int = 120,
    ):
        self.base_url = base_url.rstrip("/")
        self.model_name = model_name
        self.context_length = context_length
        self.timeout = timeout
        self._client = httpx.AsyncClient(timeout=self.timeout)

    async def generate_text(self, request: GenerationRequest) -> GenerationResponse:
        start_time = time.time()
        
        # Build prompt
        prompt = request.prompt
        if request.system_prompt:
            # Simple concatenation for raw completion, but Ollama supports system prompts
            # via the /api/generate endpoint
            pass

        model_to_use = request.model if request.model else self.model_name
        
        payload = {
            "model": model_to_use,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": request.temperature,
                "num_ctx": self.context_length,
            }
        }
        
        if request.system_prompt:
            payload["system"] = request.system_prompt
            
        if request.images:
            payload["images"] = request.images
            
        if request.response_format:
            payload["format"] = request.response_format
            
        if request.max_tokens:
            payload["options"]["num_predict"] = request.max_tokens

        try:
            response = await self._client.post(
                f"{self.base_url}/api/generate",
                json=payload
            )
            response.raise_for_status()
            data = response.json()
            
            latency_ms = (time.time() - start_time) * 1000
            
            # Extract usage stats if available
            eval_count = data.get("eval_count", 0)
            prompt_eval_count = data.get("prompt_eval_count", 0)
            
            return GenerationResponse(
                text=data.get("response", ""),
                model=self.model_name,
                provider="ollama",
                usage={
                    "total_tokens": eval_count + prompt_eval_count,
                    "prompt_tokens": prompt_eval_count,
                    "completion_tokens": eval_count,
                },
                latency_ms=latency_ms
            )
            
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                raise RuntimeError(f"Ollama model '{self.model_name}' not found. Please install it.")
            raise RuntimeError(f"Ollama generation failed (HTTP {e.response.status_code}): {e}")
        except httpx.ReadTimeout as e:
            raise RuntimeError(f"Ollama generation timed out after {self.timeout}s: {e}")
        except httpx.ConnectError as e:
            raise RuntimeError(f"Ollama connection refused at {self.base_url}. Is Ollama running?")
        except httpx.RequestError as e:
            raise RuntimeError(f"Ollama network error: {e}")

    async def get_status(self) -> ModelStatus:
        start_time = time.time()
        try:
            # Check if model is available
            response = await self._client.get(f"{self.base_url}/api/tags")
            response.raise_for_status()
            data = response.json()
            
            models = [m.get("name") for m in data.get("models", [])]
            is_ready = self.model_name in models
            
            # Only count latency if we found the model or reached the daemon
            latency_ms = (time.time() - start_time) * 1000
            
            return ModelStatus(
                name=self.model_name,
                provider="ollama",
                is_ready=is_ready,
                context_length=self.context_length,
                local_only=True,
                latency_ms=latency_ms,
                error=None if is_ready else f"Model '{self.model_name}' not found in Ollama registry"
            )
            
        except httpx.RequestError as e:
            return ModelStatus(
                name=self.model_name,
                provider="ollama",
                is_ready=False,
                context_length=self.context_length,
                local_only=True,
                error=f"Connection failed: {e}"
            )
        except Exception as e:
            return ModelStatus(
                name=self.model_name,
                provider="ollama",
                is_ready=False,
                context_length=self.context_length,
                local_only=True,
                error=f"Unexpected error: {e}"
            )

    async def embed_batch(self, texts: list[str], model: str) -> list[list[float]]:
        try:
            response = await self._client.post(
                f"{self.base_url}/api/embed",
                json={
                    "model": model,
                    "input": texts
                }
            )
            response.raise_for_status()
            data = response.json()
            return data.get("embeddings", [])
        except httpx.HTTPStatusError as e:
            if e.response.status_code == 404:
                raise RuntimeError(f"Ollama embedding model '{model}' not found.")
            raise RuntimeError(f"Ollama embed failed (HTTP {e.response.status_code}): {e}")
        except httpx.ReadTimeout as e:
            raise RuntimeError(f"Ollama embedding timed out after {self.timeout}s: {e}")
        except httpx.ConnectError as e:
            raise RuntimeError(f"Ollama connection refused at {self.base_url}. Is Ollama running?")
        except httpx.RequestError as e:
            raise RuntimeError(f"Ollama embed network error: {e}")
