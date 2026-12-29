"""Application configuration loaded from environment variables and defaults."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

EngineChoice = Literal["auto", "hybrid", "semantic", "lexical"]
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR"]

DEFAULT_REPO_ROOT = Path(__file__).resolve().parents[2]


class AppSettings(BaseSettings):
    """Typed, environment-driven settings for Resume Screener & ATS Matcher."""

    model_config = SettingsConfigDict(
        env_prefix="ATS_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    scoring_engine: EngineChoice = "auto"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_local_only: bool = False
    database_path: Path = Path("data/resume_screener.db")

    max_file_size_mb: int = Field(default=5, ge=1, le=25)
    max_resumes_per_run: int = Field(default=50, ge=1, le=500)
    max_pdf_pages: int = Field(default=25, ge=1, le=200)
    max_text_chars: int = Field(default=200_000, ge=1_000, le=1_000_000)

    max_docx_uncompressed_mb: int = Field(default=25, ge=1, le=100)
    max_docx_entries: int = Field(default=1_000, ge=10, le=10_000)
    max_docx_compression_ratio: int = Field(default=100, ge=10, le=1_000)

    weight_similarity: float = Field(default=0.40, ge=0.0, le=1.0)
    weight_required_skills: float = Field(default=0.35, ge=0.0, le=1.0)
    weight_preferred_skills: float = Field(default=0.10, ge=0.0, le=1.0)
    weight_experience: float = Field(default=0.10, ge=0.0, le=1.0)
    weight_education: float = Field(default=0.05, ge=0.0, le=1.0)

    shortlist_threshold: float = Field(default=70.0, ge=0.0, le=100.0)
    blind_screening_default: bool = False
    log_level: LogLevel = "INFO"

    @field_validator("embedding_model")
    @classmethod
    def validate_embedding_model(cls, value: str) -> str:
        """Ensure embedding model identifier is non-empty and trimmed."""
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("embedding_model must not be empty.")
        return cleaned

    @property
    def max_file_size_bytes(self) -> int:
        """Return max allowed upload size in bytes."""
        return self.max_file_size_mb * 1024 * 1024

    @property
    def max_docx_uncompressed_bytes(self) -> int:
        """Return max allowed uncompressed DOCX archive size in bytes."""
        return self.max_docx_uncompressed_mb * 1024 * 1024


def resolve_project_path(relative_path: str, base_dir: Path | None = None) -> Path:
    """Resolve a repository asset path safely relative to the project root."""
    root = (base_dir or DEFAULT_REPO_ROOT).resolve()
    candidate = (root / relative_path).resolve()
    if not candidate.is_relative_to(root):
        raise ValueError(f"Path '{relative_path}' escapes project root.")
    return candidate


@lru_cache(maxsize=1)
def get_settings() -> AppSettings:
    """Return cached singleton settings loaded from environment."""
    return AppSettings()
