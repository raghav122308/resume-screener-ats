"""Plain-text and Markdown resume parser."""

from __future__ import annotations

from resume_screener.config import AppSettings, get_settings
from resume_screener.exceptions import ResumeParsingError
from resume_screener.parsers.base import truncate_text


class PlainTextParser:
    """Decode UTF-8 (with safe latin-1 fallback) plain-text and Markdown files."""

    def __init__(self, settings: AppSettings | None = None) -> None:
        self._settings = settings or get_settings()

    def extract_text(self, content: bytes, filename: str) -> tuple[str, tuple[str, ...]]:
        """Decode raw bytes into normalized text."""
        warnings: list[str] = []
        text: str | None = None

        for encoding in ("utf-8-sig", "utf-8"):
            try:
                text = content.decode(encoding)
                break
            except UnicodeDecodeError:
                continue

        if text is None:
            try:
                text = content.decode("latin-1")
                warnings.append(f"Decoded '{filename}' using latin-1 fallback encoding.")
            except UnicodeDecodeError as exc:
                raise ResumeParsingError(f"Could not decode text file '{filename}'.") from exc

        cleaned, trunc_warnings = truncate_text(text, self._settings.max_text_chars)
        warnings.extend(trunc_warnings)
        return cleaned, tuple(warnings)
