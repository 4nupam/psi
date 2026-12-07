"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT_ENV_PATH = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    """Strongly typed environment configuration for the modular monolith."""

    model_config = SettingsConfigDict(
        env_file=(".env", str(ROOT_ENV_PATH)),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AI Knowledge & Decision Assistant API"
    app_version: str = "0.1.0"
    environment: str = "development"
    log_level: str = "INFO"

    # Database
    database_url: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/psi_assistant"
    )
    test_database_url: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/psi_assistant_test"
    )
    db_pool_size: int = 10
    db_max_overflow: int = 20

    # Security
    jwt_secret_key: str = Field(default="dev-only-change-before-production-minimum-32-chars")
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 60
    token_encryption_key: str = Field(default="")

    # CORS & URLs
    frontend_origin: str = "http://localhost:3000"
    public_app_base_url: str = "http://localhost:3000"
    backend_api_url: str = "http://localhost:8000"

    # Private Storage & Mandatory PDF Limits
    storage_dir: str = "./storage"
    max_docs_per_org: int = 10
    max_pages_per_pdf: int = 20
    max_pdf_size_bytes: int = 10 * 1024 * 1024  # 10 MB

    # AI / LLM
    llm_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    llm_timeout_seconds: int = 30
    llm_max_retries: int = 2

    # Embeddings & Retrieval
    embedding_model_name: str = "BAAI/bge-small-en-v1.5"
    embedding_dim: int = 384
    retrieval_top_k: int = 6
    retrieval_min_score: float = 0.30

    # System 1 Decision Engine
    system1_provider: str = "laya"
    laya_model_id: str = "convaiinnovations/laya-typed-decisions"
    typesafe_api_key: str = ""

    # Worker
    worker_poll_interval_seconds: float = 1.5

    @property
    def storage_path(self) -> Path:
        path = Path(self.storage_dir)
        if not path.is_absolute():
            path = Path(__file__).resolve().parents[2] / path
        return path


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings singleton."""
    return Settings()
