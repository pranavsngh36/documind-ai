from typing import Literal

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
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
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("chunk_overlap must be less than chunk_size")
        if (self.embedding_provider == "openai" or self.answer_provider == "openai") and (
            not self.openai_api_key or not self.openai_api_key.get_secret_value()
        ):
            raise ValueError("OpenAI provider requires OPENAI_API_KEY")
        return self
