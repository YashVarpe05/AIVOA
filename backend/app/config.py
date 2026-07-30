from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime configuration.

    Groq retired the assignment's requested ``gemma2-9b-it`` model on
    2025-10-08. The assignment explicitly names
    ``llama-3.3-70b-versatile`` as its context-capable alternative, so that
    Groq-hosted model is the submission default. It uses GROQ_API_KEY; it does
    not use an OpenAI API key.
    """

    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "AIVOA Complaints API"
    app_version: str = "1.0.0"
    environment: str = "development"
    api_prefix: str = "/api"

    # PostgreSQL is the intended assignment database. SQLite keeps the project
    # runnable for an evaluator who has not started infrastructure yet.
    database_url: str = "sqlite:///./aivoa_demo.db"

    groq_api_key: str | None = None
    groq_model: str = "llama-3.3-70b-versatile"
    force_demo_mode: bool = False
    llm_timeout_seconds: float = 30.0

    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:4173",
        ]
    )
    max_upload_bytes: int = 10 * 1024 * 1024
    max_extracted_characters: int = 60_000
    allowed_upload_extensions: set[str] = Field(
        default_factory=lambda: {".pdf", ".eml", ".txt"}
    )

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_origins(cls, value: object) -> object:
        if isinstance(value, str) and not value.lstrip().startswith("["):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("allowed_upload_extensions", mode="before")
    @classmethod
    def parse_extensions(cls, value: object) -> object:
        if isinstance(value, str) and not value.lstrip().startswith("["):
            return {item.strip().lower() for item in value.split(",") if item.strip()}
        return value

    @property
    def llm_enabled(self) -> bool:
        return bool(self.groq_api_key) and not self.force_demo_mode

    @property
    def upload_extensions_display(self) -> str:
        return ", ".join(sorted(self.allowed_upload_extensions))

    def safe_filename(self, filename: str) -> str:
        return Path(filename).name


@lru_cache
def get_settings() -> Settings:
    return Settings()
