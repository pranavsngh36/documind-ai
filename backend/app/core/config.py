import re
from typing import Literal
from uuid import UUID

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

LOCAL_WORKSPACE = UUID("00000000-0000-0000-0000-000000000001")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)
    auth_mode: Literal["local", "token"] = "local"
    workspace_token_hashes: dict[UUID, SecretStr] = Field(default_factory=dict)
    workspace_id: UUID = Field(default=LOCAL_WORKSPACE, exclude=True)
    allowed_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:8000",
            "http://127.0.0.1:8000",
        ]
    )
    requests_per_minute: int = Field(default=240, ge=10, le=10000)
    expensive_requests_per_minute: int = Field(default=30, ge=1, le=1000)
    workspace_max_documents: int = Field(default=100, ge=1, le=10000)
    workspace_max_bytes: int = Field(default=100 * 1024 * 1024, ge=1024, le=10_000_000_000)
    workspace_max_conversations: int = Field(default=100, ge=1, le=10000)
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "documind"
    postgres_user: str = "documind"
    postgres_password: SecretStr = SecretStr("documind_dev")
    redis_url: SecretStr = SecretStr("redis://localhost:6379/0")
    dependency_timeout: int = Field(default=2, ge=1, le=5)
    max_upload_bytes: int = Field(default=25 * 1024 * 1024, ge=1024, le=25 * 1024 * 1024)
    max_pdf_pages: int = Field(default=300, ge=1, le=500)
    max_document_chars: int = Field(default=2_000_000, ge=1000, le=5_000_000)
    chunk_size: int = Field(default=500, ge=32, le=1000)
    chunk_overlap: int = Field(default=100, ge=0, le=999)
    chunk_strategy: Literal["fixed", "sentence", "semantic"] = "fixed"
    semantic_threshold: float = Field(default=0.35, ge=0, le=1)
    embedding_provider: Literal["hash", "openai"] = "hash"
    openai_api_key: SecretStr | None = None
    answer_provider: Literal["extractive", "openai"] = "extractive"
    openai_answer_model: str = Field(default="gpt-5-mini", min_length=1, max_length=100)
    retrieval_min_similarity: float = Field(default=0.15, ge=0, le=1)
    job_max_attempts: int = Field(default=3, ge=1, le=5)
    job_lease_seconds: int = Field(default=600, ge=60, le=3600)

    @model_validator(mode="after")
    def validate_ingestion(self) -> "Settings":
        hashes = [secret.get_secret_value() for secret in self.workspace_token_hashes.values()]
        if self.auth_mode == "token" and not hashes:
            raise ValueError("Token mode requires workspace token hashes")
        if len(set(hashes)) != len(hashes) or any(
            not re.fullmatch(r"[0-9a-f]{64}", h) for h in hashes
        ):
            raise ValueError("Workspace token hashes must be distinct lowercase SHA-256 digests")
        if "*" in self.allowed_origins:
            raise ValueError("Wildcard origins are not permitted")
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be less than chunk_size")
        if (self.embedding_provider == "openai" or self.answer_provider == "openai") and (
            not self.openai_api_key or not self.openai_api_key.get_secret_value()
        ):
            raise ValueError("OpenAI provider requires OPENAI_API_KEY")
        return self
