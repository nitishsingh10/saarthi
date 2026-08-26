"""
Integration tests for SAARTHI Models endpoints.

Verifies:
- Model Status endpoint
- Text generation endpoint
- Authentication enforcement
- Error handling
"""

import pytest
from unittest.mock import AsyncMock, patch

from backend.models.manager import GenerationResponse, ModelStatus
from backend.models.service import get_model_manager
from tests.conftest import auth_header


@pytest.fixture
def mock_model_manager(app):
    """Mock the model manager via FastAPI dependency override."""
    mock_manager = AsyncMock()
    
    # Return mocked manager from the dependency
    app.dependency_overrides[get_model_manager] = lambda: mock_manager
    yield mock_manager
    
    # Cleanup
    if get_model_manager in app.dependency_overrides:
        del app.dependency_overrides[get_model_manager]


class TestModelStatus:
    """Test GET /api/models/status."""

    def test_status_requires_auth(self, client):
        response = client.get("/api/models/status")
        assert response.status_code == 401

    def test_status_success(self, client, user_token, app):
        response = client.get("/api/models/status", headers=auth_header(user_token))
        assert response.status_code == 200
        data = response.json()
        assert "is_ready" in data
        assert "provider" in data
        assert "name" in data


class TestModelGeneration:
    """Test POST /api/models/generate."""

    def test_generate_requires_auth(self, client):
        response = client.post(
            "/api/models/generate",
            json={"prompt": "Hello world"},
        )
        assert response.status_code == 401

    def test_generate_success_with_mock(self, client, user_token, mock_model_manager):
        """Test generation using a mock to isolate API logic."""
        mock_response = GenerationResponse(
            text="This is a mocked response.",
            model="mocked-model",
            provider="mocked",
            usage={"total_tokens": 10},
            latency_ms=150.5
        )
        mock_model_manager.generate_text.return_value = mock_response

        response = client.post(
            "/api/models/generate",
            json={"prompt": "Hello world", "temperature": 0.5},
            headers=auth_header(user_token),
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["text"] == "This is a mocked response."
        assert data["provider"] == "mocked"
        
        # Verify mock was called with correct parameters
        call_args = mock_model_manager.generate_text.call_args[0][0]
        assert call_args.prompt == "Hello world"
        assert call_args.temperature == 0.5

    def test_generate_handles_provider_error(self, client, user_token, mock_model_manager):
        """Test how the API handles a failure in the underlying provider."""
        mock_model_manager.generate_text.side_effect = RuntimeError("Connection refused")

        response = client.post(
            "/api/models/generate",
            json={"prompt": "Hello world"},
            headers=auth_header(user_token),
        )
        
        # Should return 502 Bad Gateway when upstream model fails
        assert response.status_code == 502
        assert "Connection refused" in response.json()["detail"]
