"""Unified resume parsing factory combining validation, NLP extraction, and PII redaction."""

from __future__ import annotations

from pathlib import Path

from resume_screener.config import AppSettings, get_settings
from resume_screener.models import ParsedResume, SourceFormat
from resume_screener.nlp.experience_extractor import (
    extract_education_level,
    extract_experience_years,
)
from resume_screener.nlp.preprocessing import (
    clean_text,
    extract_contact_info,
    infer_candidate_name,
    redact_pii,
)
from resume_screener.nlp.skill_extractor import extract_skills_with_categories
from resume_screener.parsers.base import DocumentParser
from resume_screener.parsers.docx_parser import DocxParser
from resume_screener.parsers.pdf_parser import PdfParser
from resume_screener.parsers.security import (
    detect_and_validate_file,
    sha256_hex,
    validate_safe_file_path,
)
from resume_screener.parsers.text_parser import PlainTextParser

__all__ = [
    "DocxParser",
    "PdfParser",
    "PlainTextParser",
    "extract_raw_text",
    "parse_resume_bytes",
    "parse_resume_path",
]


def _get_parser(source_format: SourceFormat, settings: AppSettings) -> DocumentParser:
    if source_format == "pdf":
        return PdfParser(settings)
    if source_format == "docx":
        return DocxParser(settings)
    return PlainTextParser(settings)


def extract_raw_text(
    filename: str,
    content: bytes,
    settings: AppSettings | None = None,
) -> tuple[str, SourceFormat, str, tuple[str, ...]]:
    """Validate and extract raw text from an uploaded resume or job description."""
    cfg = settings or get_settings()
    safe_name, source_format = detect_and_validate_file(filename, content, cfg)
    parser = _get_parser(source_format, cfg)
    raw_text, warnings = parser.extract_text(content, safe_name)
    return safe_name, source_format, raw_text, warnings


def parse_resume_bytes(
    filename: str,
    content: bytes,
    settings: AppSettings | None = None,
) -> ParsedResume:
    """Parse raw uploaded bytes into a structured ``ParsedResume`` model."""
    cfg = settings or get_settings()
    safe_name, source_format, raw_text, warnings = extract_raw_text(filename, content, cfg)
    content_hash = sha256_hex(content)
    cleaned = clean_text(raw_text)
    contact = extract_contact_info(raw_text)
    display_name = infer_candidate_name(raw_text, safe_name)
    redacted = redact_pii(raw_text, display_name, contact)
    skills, by_category = extract_skills_with_categories(raw_text)
    experience_years = extract_experience_years(raw_text)
    education_level = extract_education_level(raw_text)

    return ParsedResume(
        candidate_id=content_hash[:12],
        filename=safe_name,
        source_format=source_format,
        display_name=display_name,
        raw_text=raw_text,
        cleaned_text=cleaned,
        redacted_text=redacted,
        content_hash=content_hash,
        contact=contact,
        skills=skills,
        skills_by_category=by_category,
        experience_years=experience_years,
        education_level=education_level,
        word_count=len(cleaned.split()),
        char_count=len(raw_text),
        warnings=warnings,
    )


def parse_resume_path(
    file_path: Path,
    allowed_root: Path | None = None,
    settings: AppSettings | None = None,
) -> ParsedResume:
    """Read and parse a local resume file safely within ``allowed_root``."""
    root = allowed_root or file_path.parent
    safe_path = validate_safe_file_path(file_path, root)
    content = safe_path.read_bytes()
    return parse_resume_bytes(safe_path.name, content, settings=settings)
