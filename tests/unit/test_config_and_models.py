"""Unit tests for configuration and Pydantic domain models."""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from resume_screener.config import AppSettings, resolve_project_path
from resume_screener.models import (
    DataQualityCheckResult,
    DataQualityReport,
    EducationLevel,
    ScoringWeights,
)


@pytest.mark.unit
def test_settings_defaults_and_byte_limits() -> None:
    cfg = AppSettings(max_file_size_mb=4, max_docx_uncompressed_mb=12)
    assert cfg.max_file_size_bytes == 4 * 1024 * 1024
    assert cfg.max_docx_uncompressed_bytes == 12 * 1024 * 1024


@pytest.mark.unit
def test_settings_rejects_blank_embedding_model() -> None:
    with pytest.raises(ValidationError):
        AppSettings(embedding_model="   ")


@pytest.mark.unit
def test_resolve_project_path_blocks_traversal() -> None:
    resolved = resolve_project_path("sql/schema.sql")
    assert resolved.name == "schema.sql"
    with pytest.raises(ValueError, match="escapes project root"):
        resolve_project_path("../../etc/passwd")


@pytest.mark.unit
def test_scoring_weights_normalization_and_zero_validation() -> None:
    weights = ScoringWeights(
        similarity=2.0,
        required_skills=2.0,
        preferred_skills=0.0,
        experience=0.0,
        education=0.0,
    ).normalized()
    assert pytest.approx(weights.similarity, rel=1e-6) == 0.5
    assert pytest.approx(weights.required_skills, rel=1e-6) == 0.5
    assert weights.education == 0.0

    with pytest.raises(ValidationError, match="greater than zero"):
        ScoringWeights(
            similarity=0.0,
            required_skills=0.0,
            preferred_skills=0.0,
            experience=0.0,
            education=0.0,
        )


@pytest.mark.unit
def test_education_rank_order() -> None:
    assert (
        EducationLevel.UNSPECIFIED.rank
        < EducationLevel.DIPLOMA.rank
        < EducationLevel.BACHELOR.rank
        < EducationLevel.MASTER.rank
        < EducationLevel.PHD.rank
    )


@pytest.mark.unit
def test_data_quality_report_all_passed_property() -> None:
    empty = DataQualityReport(database_path="mem.db", checks=())
    assert not empty.all_passed

    passing = DataQualityReport(
        database_path="mem.db",
        checks=(DataQualityCheckResult(check_name="c1", violation_count=0, passed=True),),
    )
    assert passing.all_passed

    failing = DataQualityReport(
        database_path="mem.db",
        checks=(
            DataQualityCheckResult(check_name="c1", violation_count=0, passed=True),
            DataQualityCheckResult(check_name="c2", violation_count=2, passed=False),
        ),
    )
    assert not failing.all_passed
