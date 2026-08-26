"""
Unit tests for SAARTHI Configuration.
"""

import os
from backend.config import Settings


class TestConfig:
    """Test configuration loading."""

    def test_default_settings(self):
        settings = Settings(
            _env_file=None,  # Don't load .env for testing
        )
        assert settings.app_name == "SAARTHI"
        assert settings.server_host == "0.0.0.0"
        assert settings.server_port == 8000
        assert settings.external_api_enabled is False

    def test_cors_origins_wildcard(self):
        settings = Settings(cors_origins="*", _env_file=None)
        assert settings.cors_origin_list == ["*"]

    def test_cors_origins_multiple(self):
        settings = Settings(
            cors_origins="http://localhost:3000, http://192.168.1.10:8000",
            _env_file=None,
        )
        assert settings.cors_origin_list == [
            "http://localhost:3000",
            "http://192.168.1.10:8000",
        ]

    def test_is_development(self):
        settings = Settings(environment="development", _env_file=None)
        assert settings.is_development is True

        settings = Settings(environment="production", _env_file=None)
        assert settings.is_development is False

    def test_environment_variable_override(self):
        """Settings should be overridable via environment variables."""
        os.environ["SAARTHI_SERVER_PORT"] = "9999"
        try:
            settings = Settings(_env_file=None)
            assert settings.server_port == 9999
        finally:
            del os.environ["SAARTHI_SERVER_PORT"]
