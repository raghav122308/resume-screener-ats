"""DOCX resume parser extracting paragraphs and table cells safely."""

from __future__ import annotations

import io

from docx import Document
from docx.opc.exceptions import PackageNotFoundError

from resume_screener.config import AppSettings, get_settings
from resume_screener.exceptions import ResumeParsingError
from resume_screener.parsers.base import truncate_text


class DocxParser:
    """Extract readable text from validated DOCX files."""

    def __init__(self, settings: AppSettings | None = None) -> None:
        self._settings = settings or get_settings()

    def extract_text(self, content: bytes, filename: str) -> tuple[str, tuple[str, ...]]:
        """Extract text from paragraphs and tables inside a DOCX document."""
        try:
            doc = Document(io.BytesIO(content))
        except (PackageNotFoundError, ValueError, KeyError, OSError) as exc:
            raise ResumeParsingError(f"Failed to parse DOCX '{filename}'.") from exc

        parts: list[str] = []
        for paragraph in doc.paragraphs:
            text = paragraph.text.strip()
            if text:
                parts.append(text)

        for table in doc.tables:
            for row in table.rows:
                row_values = [cell.text.strip() for cell in row.cells if cell.text.strip()]
                if row_values:
                    parts.append(" | ".join(row_values))

        combined = "\n".join(parts)
        if not combined.strip():
            raise ResumeParsingError(f"No readable text extracted from DOCX '{filename}'.")

        truncated, warnings = truncate_text(combined, self._settings.max_text_chars)
        return truncated, warnings
