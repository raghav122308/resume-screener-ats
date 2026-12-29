"""Unit tests for canonical skill extraction, JD sectioning, experience, and education."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest

from resume_screener.models import EducationLevel
from resume_screener.nlp.experience_extractor import (
    extract_education_level,
    extract_experience_years,
    extract_min_experience_years,
)
from resume_screener.nlp.skill_extractor import extract_skills, parse_job_description
from resume_screener.nlp.taxonomy import build_category_map, find_canonical_skill


@pytest.mark.unit
def test_skill_aliases_and_boundary_safety() -> None:
    text = (
        "Built microservices with k8s, postgres, sklearn, SBERT, HF transformers, "
        "LLMs, and cicd pipelines. Going great at reading books!"
    )
    skills = set(extract_skills(text))
    assert {
        "Kubernetes",
        "PostgreSQL",
        "scikit-learn",
        "Sentence Transformers",
        "Hugging Face",
        "Large Language Models",
        "CI/CD",
    }.issubset(skills)
    # Disambiguated single-token languages must not trigger on regular English prose.
    assert "Go" not in skills
    assert "R" not in skills


@pytest.mark.unit
def test_explicit_go_and_r_matching() -> None:
    skills = set(extract_skills("Languages: Python, Go, R programming, C++, C#"))
    assert {"Python", "Go", "R", "C++", "C#"}.issubset(skills)


@pytest.mark.unit
def test_taxonomy_helpers() -> None:
    category_map = build_category_map()
    assert category_map["PyTorch"] == "NLP & AI"
    assert find_canonical_skill("k8s") == ("Kubernetes", "MLOps & Cloud")
    assert find_canonical_skill("GraphTheoryTool") == ("GraphTheoryTool", "Custom")


@pytest.mark.unit
def test_parse_job_description_sections_and_overrides() -> None:
    jd_text = """
    ML Platform Engineer
    Required Qualifications
    - 4+ years experience with Python, Docker, and Kubernetes.
    - Bachelor's degree in Computer Science.

    Preferred Qualifications
    - Nice to have: MLflow, Prometheus, and Docker.
    """
    jd = parse_job_description(
        jd_text,
        extra_required_skills=["postgres", "CustomSkillX"],
        extra_preferred_skills=["redis"],
    )
    assert jd.title == "ML Platform Engineer"
    assert "Python" in jd.required_skills
    assert "PostgreSQL" in jd.required_skills
    assert "CustomSkillX" in jd.required_skills
    assert "MLflow" in jd.preferred_skills
    assert "Redis" in jd.preferred_skills
    # Skills cannot be duplicated across required and preferred tiers.
    assert "Docker" not in jd.preferred_skills
    assert jd.min_experience_years == 4.0
    assert jd.required_education == EducationLevel.BACHELOR


@pytest.mark.unit
def test_parse_job_description_without_headers_falls_back_to_all_skills() -> None:
    jd = parse_job_description("Seeking Python, SQL, and FastAPI engineer.")
    assert {"Python", "SQL", "FastAPI"}.issubset(set(jd.required_skills))


@pytest.mark.unit
def test_experience_interval_merging_avoids_double_counting() -> None:
    ref = datetime(2025, 12, 1, tzinfo=UTC)
    text = (
        "Role A: Jan 2021 - Dec 2023\n"
        "Role B (overlapping): Jun 2022 - Dec 2024\n"
    )
    # Union is Jan 2021 - Dec 2024 inclusive = 48 months = 4.0 years (not 5.5).
    assert extract_experience_years(text, reference_date=ref) == 4.0
    assert extract_min_experience_years("At least 3+ years of Python required") == 3.0
    assert extract_min_experience_years("No years stated") == 0.0


@pytest.mark.unit
def test_extract_education_levels() -> None:
    assert extract_education_level("Ph.D. in Artificial Intelligence") == EducationLevel.PHD
    assert extract_education_level("M.Tech in Data Science") == EducationLevel.MASTER
    assert extract_education_level("B.Tech in CSE") == EducationLevel.BACHELOR
    assert extract_education_level("Diploma in IT") == EducationLevel.DIPLOMA
    assert extract_education_level("Self-taught developer") == EducationLevel.UNSPECIFIED
