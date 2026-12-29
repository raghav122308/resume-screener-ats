"""Custom exception hierarchy for Resume Screener & ATS Matcher."""

from __future__ import annotations


class ResumeScreenerError(Exception):
    """Base exception for all application errors."""


class FileValidationError(ResumeScreenerError):
    """Raised when an uploaded or local file fails security or format validation."""


class ResumeParsingError(ResumeScreenerError):
    """Raised when extracting text from a resume document fails."""


class ScoringEngineError(ResumeScreenerError):
    """Raised when a requested NLP similarity engine cannot run."""


class StorageError(ResumeScreenerError):
    """Raised when SQLite warehouse persistence or migration fails."""


class DataQualityError(ResumeScreenerError):
    """Raised when automated data-quality checks fail."""
