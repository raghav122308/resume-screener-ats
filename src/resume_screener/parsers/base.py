"""Base parser interface and shared text normalization utilities."""

from __future__ import annotations

from typing import Protocol


class DocumentParser(Protocol):
    """Protocol implemented by every file-format text extractor."""

    def extract_text(self, content: bytes, filename: str) -> tuple[str, tuple[str, ...]]:
        """Extract raw text and any non-fatal warnings from document bytes."""
        ...


def truncate_text(text: str, max_chars: int) -> tuple[str, tuple[str, ...]]:
    """Trim extracted document text to ``max_chars`` and report a warning if truncated."""
    if len(text) <= max_chars:
        return text, ()
    return (
        text[:max_chars],
        (f"Document text truncated to {max_chars:,} characters for safety.",),
    )
