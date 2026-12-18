from pydantic import Field, SecretStr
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
