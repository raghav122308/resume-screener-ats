"""Pydantic domain models shared across parsers, NLP, matching, ETL, and UI."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

EngineUsed = Literal["hybrid", "semantic", "lexical"]
EngineRequested = Literal["auto", "hybrid", "semantic", "lexical"]
SourceFormat = Literal["pdf", "docx", "txt", "md"]


class EducationLevel(StrEnum):
    """Normalized education attainment hierarchy."""

    UNSPECIFIED = "Unspecified"
    DIPLOMA = "Diploma / Associate"
    BACHELOR = "Bachelor's"
    MASTER = "Master's"
    PHD = "PhD / Doctorate"

    @property
    def rank(self) -> int:
        """Return ordinal rank for education alignment comparison."""
        mapping = {
            EducationLevel.UNSPECIFIED: 0,
            EducationLevel.DIPLOMA: 1,
            EducationLevel.BACHELOR: 2,
            EducationLevel.MASTER: 3,
            EducationLevel.PHD: 4,
        }
        return mapping[self]


class ContactInfo(BaseModel):
    """Contact fields extracted from a resume header."""

    model_config = ConfigDict(frozen=True)

    email: str | None = None
    phone: str | None = None
    linkedin_url: str | None = None
    github_url: str | None = None


class ParsedResume(BaseModel):
    """Normalized representation of an ingested candidate resume."""

    model_config = ConfigDict(frozen=True)

    candidate_id: str
    filename: str
    source_format: SourceFormat
    display_name: str
    raw_text: str
    cleaned_text: str
    redacted_text: str
    content_hash: str
    contact: ContactInfo = Field(default_factory=ContactInfo)
    skills: tuple[str, ...] = ()
    skills_by_category: dict[str, tuple[str, ...]] = Field(default_factory=dict)
    experience_years: float = Field(default=0.0, ge=0.0)
    education_level: EducationLevel = EducationLevel.UNSPECIFIED
    word_count: int = Field(default=0, ge=0)
    char_count: int = Field(default=0, ge=0)
    warnings: tuple[str, ...] = ()


class JobDescription(BaseModel):
    """Parsed job description with structured skill and credential targets."""

    model_config = ConfigDict(frozen=True)

    title: str
    raw_text: str
    cleaned_text: str
    content_hash: str
    required_skills: tuple[str, ...] = ()
    preferred_skills: tuple[str, ...] = ()
    skill_categories: dict[str, str] = Field(default_factory=dict)
    min_experience_years: float = Field(default=0.0, ge=0.0)
    required_education: EducationLevel = EducationLevel.UNSPECIFIED
    keywords: tuple[str, ...] = ()


class ScoringWeights(BaseModel):
    """Configurable component weights normalized to sum to 1.0."""

    model_config = ConfigDict(frozen=True)

    similarity: float = Field(default=0.40, ge=0.0)
    required_skills: float = Field(default=0.35, ge=0.0)
    preferred_skills: float = Field(default=0.10, ge=0.0)
    experience: float = Field(default=0.10, ge=0.0)
    education: float = Field(default=0.05, ge=0.0)

    @model_validator(mode="after")
    def ensure_positive_total(self) -> ScoringWeights:
        """Ensure at least one weight is positive."""
        total = (
            self.similarity
            + self.required_skills
            + self.preferred_skills
            + self.experience
            + self.education
        )
        if total <= 0.0:
            raise ValueError("At least one scoring weight must be greater than zero.")
        return self

    def normalized(self) -> ScoringWeights:
        """Return a new ScoringWeights instance scaled so all components sum to 1.0."""
        total = (
            self.similarity
            + self.required_skills
            + self.preferred_skills
            + self.experience
            + self.education
        )
        return ScoringWeights(
            similarity=self.similarity / total,
            required_skills=self.required_skills / total,
            preferred_skills=self.preferred_skills / total,
            experience=self.experience / total,
            education=self.education / total,
        )


class CategoryCoverage(BaseModel):
    """Skill match coverage for a single taxonomy category."""

    model_config = ConfigDict(frozen=True)

    category: str
    matched: int = Field(ge=0)
    total: int = Field(ge=0)
    coverage_pct: float = Field(ge=0.0, le=100.0)


class ScoreBreakdown(BaseModel):
    """Component-level scores for a single candidate, each scaled 0 to 100."""

    model_config = ConfigDict(frozen=True)

    overall_score: float = Field(ge=0.0, le=100.0)
    similarity_score: float = Field(ge=0.0, le=100.0)
    semantic_score: float | None = Field(default=None, ge=0.0, le=100.0)
    lexical_score: float = Field(ge=0.0, le=100.0)
    tfidf_score: float = Field(ge=0.0, le=100.0)
    bm25_score: float = Field(ge=0.0, le=100.0)
    required_skill_score: float = Field(ge=0.0, le=100.0)
    preferred_skill_score: float = Field(ge=0.0, le=100.0)
    experience_score: float = Field(ge=0.0, le=100.0)
    education_score: float = Field(ge=0.0, le=100.0)


class SkillGapReport(BaseModel):
    """Detailed matched vs missing skill diagnostics and recommendations."""

    model_config = ConfigDict(frozen=True)

    matched_required_skills: tuple[str, ...] = ()
    missing_required_skills: tuple[str, ...] = ()
    matched_preferred_skills: tuple[str, ...] = ()
    missing_preferred_skills: tuple[str, ...] = ()
    bonus_candidate_skills: tuple[str, ...] = ()
    matched_keywords: tuple[str, ...] = ()
    missing_keywords: tuple[str, ...] = ()
    category_coverage: tuple[CategoryCoverage, ...] = ()
    recommendations: tuple[str, ...] = ()


class CandidateMatch(BaseModel):
    """Ranked match output combining resume metadata, scores, and skill gaps."""

    model_config = ConfigDict(frozen=True)

    rank: int = Field(ge=1)
    resume: ParsedResume
    display_label: str
    is_redacted: bool
    is_shortlisted: bool
    match_band: str
    scores: ScoreBreakdown
    gaps: SkillGapReport


class ScreeningResult(BaseModel):
    """Full result object returned by a screening run."""

    model_config = ConfigDict(frozen=True)

    run_id: str = Field(default_factory=lambda: uuid4().hex[:12])
    executed_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    job: JobDescription
    engine_requested: EngineRequested
    engine_used: EngineUsed
    embedding_model: str | None = None
    fallback_reason: str | None = None
    weights: ScoringWeights
    shortlist_threshold: float = Field(ge=0.0, le=100.0)
    blind_screening: bool = False
    matches: tuple[CandidateMatch, ...] = ()
    skipped_files: tuple[tuple[str, str], ...] = ()


class DataQualityCheckResult(BaseModel):
    """Result of executing a single SQL data-quality validation check."""

    model_config = ConfigDict(frozen=True)

    check_name: str
    violation_count: int = Field(ge=0)
    passed: bool


class DataQualityReport(BaseModel):
    """Aggregated outcome of all automated DWH data-quality checks."""

    model_config = ConfigDict(frozen=True)

    database_path: str
    executed_at: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
    checks: tuple[DataQualityCheckResult, ...] = ()
    row_counts: dict[str, int] = Field(default_factory=dict)

    @property
    def all_passed(self) -> bool:
        """Return True only when every validation check passed."""
        return bool(self.checks) and all(check.passed for check in self.checks)
