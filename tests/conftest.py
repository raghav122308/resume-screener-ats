"""Shared pytest fixtures and synthetic document generators."""

from __future__ import annotations

import io
import zipfile
from collections.abc import Sequence
from pathlib import Path

import fitz
import numpy as np
import pytest
from docx import Document
from numpy.typing import NDArray

from resume_screener.config import DEFAULT_REPO_ROOT, AppSettings
from resume_screener.storage import ScreeningRepository

SAMPLE_JD_DIR = DEFAULT_REPO_ROOT / "sample_data" / "job_descriptions"
SAMPLE_RESUMES_DIR = DEFAULT_REPO_ROOT / "sample_data" / "resumes"


class FakeEmbeddingBackend:
    """Deterministic bag-of-keywords embedding backend for unit and integration tests."""

    def __init__(
        self,
        vocabulary: Sequence[str] = ("python", "nlp", "sql", "react", "aws"),
    ) -> None:
        self._vocab = tuple(v.lower() for v in vocabulary)

    @property
    def model_name(self) -> str:
        return "fake/deterministic-mini"

    def encode(self, texts: Sequence[str]) -> NDArray[np.float32]:
        rows: list[list[float]] = []
        for text in texts:
            lowered = text.lower()
            vec = [float(lowered.count(term)) for term in self._vocab]
            if not any(vec):
                vec = [0.001 for _ in self._vocab]
            rows.append(vec)
        arr = np.asarray(rows, dtype=np.float32)
        norms = np.linalg.norm(arr, axis=1, keepdims=True)
        norms = np.where(norms > 0.0, norms, 1.0)
        return arr / norms


def make_pdf_bytes(text: str, pages: int = 1) -> bytes:
    """Build a valid in-memory PDF containing ``text`` using PyMuPDF."""
    doc = fitz.open()
    for page_num in range(pages):
        page = doc.new_page()
        page_text = text if page_num == 0 else f"Page {page_num + 1}\n{text}"
        page.insert_text((72, 72), page_text)
    data = bytes(doc.tobytes())
    doc.close()
    return data


def make_docx_bytes(paragraphs: Sequence[str], table_rows: Sequence[Sequence[str]] = ()) -> bytes:
    """Build a valid in-memory DOCX document with optional tables."""
    doc = Document()
    for para in paragraphs:
        doc.add_paragraph(para)
    if table_rows:
        table = doc.add_table(rows=len(table_rows), cols=len(table_rows[0]))
        for r_idx, row in enumerate(table_rows):
            for c_idx, cell_val in enumerate(row):
                table.cell(r_idx, c_idx).text = cell_val
    buffer = io.BytesIO()
    doc.save(buffer)
    return buffer.getvalue()


def make_zip_bytes(entries: dict[str, bytes]) -> bytes:
    """Build a custom ZIP archive in memory (useful for DOCX security tests)."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries.items():
            archive.writestr(name, data)
    return buffer.getvalue()


@pytest.fixture
def settings(tmp_path: Path) -> AppSettings:
    """Provide isolated test settings backed by a temporary database path."""
    return AppSettings(database_path=tmp_path / "test_warehouse.db")


@pytest.fixture
def temp_repo(tmp_path: Path) -> ScreeningRepository:
    """Provide a freshly initialized temporary SQLite warehouse repository."""
    repo = ScreeningRepository(tmp_path / "warehouse.db")
    repo.initialize_schema()
    return repo


@pytest.fixture
def fake_embedder() -> FakeEmbeddingBackend:
    """Provide deterministic dense embedding stub."""
    return FakeEmbeddingBackend()


@pytest.fixture
def sample_jd_text() -> str:
    """Load the synthetic Senior NLP Engineer job description."""
    return (SAMPLE_JD_DIR / "senior_nlp_engineer.txt").read_text(encoding="utf-8")
