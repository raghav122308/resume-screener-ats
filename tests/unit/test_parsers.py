"""Unit tests for PDF, DOCX, and plain-text resume parsers."""

from __future__ import annotations

from pathlib import Path

import pytest

from resume_screener.config import AppSettings
from resume_screener.exceptions import ResumeParsingError
from resume_screener.models import EducationLevel
from resume_screener.parsers import parse_resume_bytes, parse_resume_path
from resume_screener.parsers.docx_parser import DocxParser
from resume_screener.parsers.pdf_parser import PdfParser
from resume_screener.parsers.text_parser import PlainTextParser
from tests.conftest import make_docx_bytes, make_pdf_bytes


@pytest.mark.unit
def test_parse_pdf_resume_and_page_limit_warning() -> None:
    pdf_bytes = make_pdf_bytes(
        "Anita Rao\nanita.rao@example.com\nPython, SQL, PyTorch\n"
        "Master of Science in Computer Science\n2021 - 2025",
        pages=3,
    )
    cfg = AppSettings(max_pdf_pages=2)
    resume = parse_resume_bytes("anita_rao.pdf", pdf_bytes, settings=cfg)

    assert resume.source_format == "pdf"
    assert "Python" in resume.skills
    assert "SQL" in resume.skills
    assert resume.education_level == EducationLevel.MASTER
    assert any("processed first 2" in warning for warning in resume.warnings)


@pytest.mark.unit
def test_pdf_parser_rejects_corrupt_and_blank_pdfs() -> None:
    parser = PdfParser()
    with pytest.raises(ResumeParsingError, match="Failed to parse PDF"):
        parser.extract_text(b"%PDF-1.4\ncorrupt-payload", "corrupt.pdf")

    blank_pdf = make_pdf_bytes("   ", pages=1)
    with pytest.raises(ResumeParsingError, match="No readable text"):
        parser.extract_text(blank_pdf, "blank.pdf")


@pytest.mark.unit
def test_parse_docx_with_paragraphs_and_tables() -> None:
    docx_bytes = make_docx_bytes(
        paragraphs=[
            "Vikram Mehta",
            "vikram.mehta@example.com",
            "Bachelor of Technology in Computer Science",
        ],
        table_rows=[
            ["Skills", "Python, FastAPI, Docker, PostgreSQL"],
            ["Experience", "4 years of experience"],
        ],
    )
    resume = parse_resume_bytes("vikram_mehta.docx", docx_bytes)

    assert resume.source_format == "docx"
    assert "FastAPI" in resume.skills
    assert "Docker" in resume.skills
    assert resume.experience_years >= 4.0


@pytest.mark.unit
def test_docx_parser_rejects_empty_document() -> None:
    parser = DocxParser()
    empty_docx = make_docx_bytes(paragraphs=[""])
    with pytest.raises(ResumeParsingError, match="No readable text"):
        parser.extract_text(empty_docx, "empty.docx")


@pytest.mark.unit
def test_text_parser_latin1_fallback_and_truncation() -> None:
    cfg = AppSettings(max_text_chars=1_000)
    parser = PlainTextParser(settings=cfg)

    latin_bytes = "José Silva - Python, SQL".encode("latin-1")
    text, warnings = parser.extract_text(latin_bytes, "jose.txt")
    assert "José" in text
    assert any("latin-1" in w for w in warnings)

    long_text = ("Python SQL " * 200).encode("utf-8")
    truncated, trunc_warnings = parser.extract_text(long_text, "long.txt")
    assert len(truncated) == 1_000
    assert any("truncated" in w for w in trunc_warnings)


@pytest.mark.unit
def test_parse_resume_path_reads_local_file(tmp_path: Path) -> None:
    file_path = tmp_path / "sample.md"
    file_path.write_text("Maya Das\nSkills: Python, pytest, Git\n", encoding="utf-8")
    parsed = parse_resume_path(file_path, allowed_root=tmp_path)
    assert parsed.display_name == "Maya Das"
    assert parsed.source_format == "md"
