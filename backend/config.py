"""
SAARTHI Configuration Management.

Uses Pydantic Settings to load configuration from environment variables
and .env files. All settings are prefixed with SAARTHI_ to avoid collisions.
"""

from pathlib import Path
from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_prefix="SAARTHI_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # --- Application ---
    app_name: str = "SAARTHI"
    version: str = "0.1.0"
    environment: str = "development"
    debug: bool = False

    # ──────────────────────────────────────────────
    # Model Configuration (Milestone 2)
    # ──────────────────────────────────────────────
    model_provider: str = Field(default="ollama", description="Backend provider for models")
    model_name: str = Field(default="qwen2.5:0.5b", description="Name of the text model to use")
    model_host: str = Field(default="http://localhost:11434", description="Host URL for the local model runtime")
    model_context_length: int = Field(default=8192, description="Context window size")
    model_timeout_seconds: int = Field(default=120, description="Timeout for model generation requests")
    inference_mode: str = Field(default="LOCAL", description="Operating mode for model inference")

    # ──────────────────────────────────────────────
    # Knowledge Base Configuration (Milestone 3)
    # ──────────────────────────────────────────────
    embedding_model_name: str = Field(default="nomic-embed-text", description="Name of the embedding model to use via the model provider")
    chunk_size: int = Field(default=512, description="Maximum characters or tokens per document chunk")
    chunk_overlap: int = Field(default=64, description="Overlap between consecutive chunks")
    vector_db_path: str = Field(default="./storage/chroma", description="Path to store local vector database files")
    document_storage_path: str = Field(default="./storage/documents", description="Path to store uploaded original files")

    # --- Server ---
    server_host: str = "0.0.0.0"
    server_port: int = 8000

    # --- Database ---
    database_url: str = "sqlite:///./storage/saarthi.db"

    # --- Authentication ---
    secret_key: str = "CHANGE-ME-generate-a-real-secret-key"
    access_token_expire_minutes: int = 480  # 8 hours
    jwt_algorithm: str = "HS256"

    # --- CORS ---
    cors_origins: str = "*"

    # --- Logging ---
    log_level: str = "INFO"
    log_format: str = "json"  # "json" or "console"

    # --- Sovereignty ---
    external_api_enabled: bool = False

    @property
    def cors_origin_list(self) -> list[str]:
        """Parse CORS origins from comma-separated string."""
        if self.cors_origins == "*":
            return ["*"]
        return [origin.strip() for origin in self.cors_origins.split(",")]

    @property
    def is_development(self) -> bool:
        return self.environment == "development"

    @property
    def project_root(self) -> Path:
        """Return the project root directory."""
        return Path(__file__).parent.parent

    @property
    def storage_dir(self) -> Path:
        return self.project_root / "storage"


@lru_cache()
def get_settings() -> Settings:
    """
    Cached settings instance.
    Call get_settings() anywhere to access configuration.
    The lru_cache ensures the .env file is only read once.
    """
    return Settings()
