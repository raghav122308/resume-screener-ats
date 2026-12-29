"""PDF resume parser using pypdf with PyMuPDF fallback."""

from __future__ import annotations

import io
import logging

import fitz
from pypdf import PdfReader
from pypdf.errors import DeprecationError, PdfReadError

from resume_screener.config import AppSettings, get_settings
from resume_screener.exceptions import ResumeParsingError
from resume_screener.parsers.base import truncate_text

logger = logging.getLogger(__name__)

_MIN_PYPDF_CHARS_BEFORE_FALLBACK = 40


class PdfParser:
    """Extract text from PDF files safely with page and length caps."""

    def __init__(self, settings: AppSettings | None = None) -> None:
        self._settings = settings or get_settings()

    def extract_text(self, content: bytes, filename: str) -> tuple[str, tuple[str, ...]]:
        """Extract text using ``pypdf`` and fall back to ``PyMuPDF`` for sparse results."""
        warnings: list[str] = []
        text = self._extract_with_pypdf(content, filename, warnings)

        if len(text.strip()) < _MIN_PYPDF_CHARS_BEFORE_FALLBACK:
            fallback_text = self._extract_with_pymupdf(content, filename, warnings)
            if len(fallback_text.strip()) > len(text.strip()):
                text = fallback_text
                warnings.append("Used PyMuPDF fallback for improved PDF text extraction.")

        if not text.strip():
            raise ResumeParsingError(
                f"No readable text extracted from PDF '{filename}'. It may be image-only/scanned."
            )

        truncated, trunc_warnings = truncate_text(text, self._settings.max_text_chars)
        warnings.extend(trunc_warnings)
        return truncated, tuple(warnings)

    def _extract_with_pypdf(
        self,
        content: bytes,
        filename: str,
        warnings: list[str],
    ) -> str:
        try:
            reader = PdfReader(io.BytesIO(content))
            if reader.is_encrypted:
                raise ResumeParsingError(f"PDF '{filename}' is password-protected.")
            page_count = len(reader.pages)
            pages_to_read = min(page_count, self._settings.max_pdf_pages)
            if page_count > self._settings.max_pdf_pages:
                warnings.append(
                    f"PDF has {page_count} pages; processed first {self._settings.max_pdf_pages}."
                )
            chunks = [(reader.pages[idx].extract_text() or "") for idx in range(pages_to_read)]
            return "\n".join(chunks)
        except ResumeParsingError:
            raise
        except (DeprecationError, PdfReadError, ValueError, OSError, KeyError) as exc:
            logger.debug("pypdf extraction failed for %s: %s", filename, exc)
            return ""

    def _extract_with_pymupdf(
        self,
        content: bytes,
        filename: str,
        warnings: list[str],
    ) -> str:
        try:
            with fitz.open(stream=content, filetype="pdf") as document:
                if document.needs_pass:
                    raise ResumeParsingError(f"PDF '{filename}' is password-protected.")
                page_count = document.page_count
                pages_to_read = min(page_count, self._settings.max_pdf_pages)
                if page_count > self._settings.max_pdf_pages and not any(
                    "processed first" in w for w in warnings
                ):
                    warnings.append(
                        f"PDF has {page_count} pages; processed first "
                        f"{self._settings.max_pdf_pages}."
                    )
                chunks = [str(document[idx].get_text("text")) for idx in range(pages_to_read)]
                return "\n".join(chunks)
        except ResumeParsingError:
            raise
        except (RuntimeError, ValueError, OSError) as exc:
            raise ResumeParsingError(f"Failed to parse PDF '{filename}'.") from exc
