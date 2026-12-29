"""Unit tests for file validation, sanitization, zip-bomb defense, and path checks."""

from __future__ import annotations

from pathlib import Path

import pytest

from resume_screener.config import AppSettings
from resume_screener.exceptions import FileValidationError
from resume_screener.parsers.security import (
    detect_and_validate_file,
    sanitize_filename,
    validate_safe_file_path,
)
from tests.conftest import make_zip_bytes


@pytest.mark.unit
def test_sanitize_filename_valid_and_invalid() -> None:
    assert sanitize_filename("My Resume (2026)!.pdf") == "My_Resume_2026_.pdf"
    assert sanitize_filename("folder/nested/cv.txt") == "cv.txt"

    with pytest.raises(FileValidationError, match="null byte"):
        sanitize_filename("cv.pdf\x00.txt")
    with pytest.raises(FileValidationError, match="Path traversal"):
        sanitize_filename("../secret.pdf")
    with pytest.raises(FileValidationError, match="empty"):
        sanitize_filename("///")
    with pytest.raises(FileValidationError, match="no valid characters"):
        sanitize_filename("...")


@pytest.mark.unit
def test_validate_safe_file_path(tmp_path: Path) -> None:
    root = tmp_path / "resumes"
    root.mkdir()
    ok_file = root / "alice.txt"
    ok_file.write_text("hello", encoding="utf-8")

    outside = tmp_path / "secret.txt"
    outside.write_text("nope", encoding="utf-8")

    assert validate_safe_file_path(ok_file, root) == ok_file.resolve()
    with pytest.raises(FileValidationError, match="outside allowed directory"):
        validate_safe_file_path(outside, root)
    with pytest.raises(FileValidationError, match="not found"):
        validate_safe_file_path(root / "missing.txt", root)


@pytest.mark.unit
def test_detect_and_validate_rejects_bad_types_and_signatures() -> None:
    cfg = AppSettings(max_file_size_mb=1)

    with pytest.raises(FileValidationError, match="Unsupported file type"):
        detect_and_validate_file("script.exe", b"MZ123", cfg)
    with pytest.raises(FileValidationError, match="empty"):
        detect_and_validate_file("cv.txt", b"", cfg)
    with pytest.raises(FileValidationError, match="maximum allowed size"):
        detect_and_validate_file("big.txt", b"a" * (1024 * 1024 + 1), cfg)
    with pytest.raises(FileValidationError, match="not a valid PDF"):
        detect_and_validate_file("fake.pdf", b"not really a pdf", cfg)
    with pytest.raises(FileValidationError, match="binary data"):
        detect_and_validate_file("binary.txt", b"abc\x00def", cfg)


@pytest.mark.unit
def test_docx_archive_security_guards() -> None:
    cfg = AppSettings(
        max_docx_uncompressed_mb=1,
        max_docx_entries=10,
        max_docx_compression_ratio=20,
    )

    with pytest.raises(FileValidationError, match="not a valid DOCX"):
        detect_and_validate_file("bad.docx", b"plain text", cfg)

    traversal_zip = make_zip_bytes({"../evil.xml": b"<x/>", "word/document.xml": b"<w/>"})
    with pytest.raises(FileValidationError, match="unsafe path entry"):
        detect_and_validate_file("evil.docx", traversal_zip, cfg)

    missing_doc = make_zip_bytes({"other/info.xml": b"<x/>"})
    with pytest.raises(FileValidationError, match="missing required"):
        detect_and_validate_file("incomplete.docx", missing_doc, cfg)

    too_many_entries = make_zip_bytes(
        {f"word/f{i}.xml": b"x" for i in range(12)} | {"word/document.xml": b"<w/>"}
    )
    with pytest.raises(FileValidationError, match="too many archive entries"):
        detect_and_validate_file("crowded.docx", too_many_entries, cfg)

    ratio_bomb = make_zip_bytes({"word/document.xml": b"A" * 50_000})
    with pytest.raises(FileValidationError, match="compression ratio"):
        detect_and_validate_file("bomb.docx", ratio_bomb, cfg)
