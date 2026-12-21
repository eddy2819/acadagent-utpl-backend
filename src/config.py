from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AcadAgent-UTPL"
    app_version: str = "0.1.0"

    app_env: Literal[
        "development",
        "testing",
        "production",
    ] = "development"

    app_debug: bool = False

    cors_allowed_origins: list[str] = Field(default_factory=list)

    log_level: Literal[
        "DEBUG",
        "INFO",
        "WARNING",
        "ERROR",
        "CRITICAL",
    ] = "INFO"

    database_url: SecretStr
    redis_url: SecretStr
    chroma_url: str
    ollama_url: str

    minio_endpoint: str
    minio_root_user: str
    minio_root_password: SecretStr
    minio_secure: bool
    minio_bucket: str

    ollama_chat_model: str
    ollama_embedding_model: str
    jwt_secret: SecretStr = Field(min_length=32, max_length=64)

    jwt_algorithm: Literal["HS256"] = "HS256"
    jwt_access_token_expire_minutes: int = Field(
        default=1440,
        gt=0,
    )

    max_pdf_upload_bytes: int = Field(gt=0)
    max_pdf_pages: int = Field(gt=0)


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
