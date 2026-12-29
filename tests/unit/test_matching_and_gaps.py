"""Unit tests for weighted scoring, skill gaps, blind screening, and fallback behavior."""

from __future__ import annotations

import pytest

from resume_screener.exceptions import ScoringEngineError
from resume_screener.matching.engine import screen_resumes
from resume_screener.matching.gap_analyzer import analyze_skill_gaps
from resume_screener.matching.scorer import (
    compute_score_breakdown,
    get_match_band,
    score_education,
    score_experience,
    score_skill_ratio,
)
from resume_screener.models import EducationLevel, ScoringWeights
from resume_screener.nlp.skill_extractor import parse_job_description
from resume_screener.parsers import parse_resume_bytes
from tests.conftest import FakeEmbeddingBackend


@pytest.mark.unit
def test_scorer_helper_functions() -> None:
    assert score_skill_ratio(0, 0) == 100.0
    assert score_skill_ratio(3, 4) == 75.0

    assert score_experience(5.0, 4.0) == 100.0
    assert score_experience(2.0, 4.0) == 50.0
    assert score_experience(0.0, 4.0) == 0.0
    assert score_experience(2.0, 0.0) == 100.0
    assert score_experience(0.0, 0.0) == 75.0

    assert score_education(EducationLevel.MASTER, EducationLevel.BACHELOR) == 100.0
    assert score_education(EducationLevel.UNSPECIFIED, EducationLevel.BACHELOR) == 50.0
    assert score_education(EducationLevel.BACHELOR, EducationLevel.MASTER) == 70.0
    assert score_education(EducationLevel.BACHELOR, EducationLevel.UNSPECIFIED) == 100.0

    assert get_match_band(85.0) == "Strong Match"
    assert get_match_band(70.0) == "Good Match"
    assert get_match_band(55.0) == "Partial Match"
    assert get_match_band(30.0) == "Low Match"


@pytest.mark.unit
def test_compute_score_breakdown_hybrid_and_semantic() -> None:
    weights = ScoringWeights()
    hybrid = compute_score_breakdown(
        engine_used="hybrid",
        tfidf_score=60.0,
        bm25_score=60.0,
        lexical_score=60.0,
        semantic_score=80.0,
        matched_required=2,
        total_required=2,
        matched_preferred=1,
        total_preferred=2,
        candidate_experience=5.0,
        required_experience=4.0,
        candidate_education=EducationLevel.MASTER,
        required_education=EducationLevel.BACHELOR,
        weights=weights,
    )
    assert hybrid.similarity_score == 73.0
    assert hybrid.semantic_score == 80.0

    semantic = compute_score_breakdown(
        engine_used="semantic",
        tfidf_score=40.0,
        bm25_score=40.0,
        lexical_score=40.0,
        semantic_score=90.0,
        matched_required=1,
        total_required=2,
        matched_preferred=0,
        total_preferred=1,
        candidate_experience=2.0,
        required_experience=4.0,
        candidate_education=EducationLevel.BACHELOR,
        required_education=EducationLevel.BACHELOR,
        weights=weights,
    )
    assert semantic.similarity_score == 90.0


@pytest.mark.unit
def test_gap_analyzer_and_blind_screening(fake_embedder: FakeEmbeddingBackend) -> None:
    jd = parse_job_description(
        "Senior NLP Engineer\nRequired Qualifications\n- 4+ years Python, PyTorch, SQL\n"
        "Preferred Qualifications\n- Docker, AWS\n"
    )
    strong = parse_resume_bytes(
        "strong.txt",
        b"Alice One\nalice@example.com\n5 years of experience\n"
        b"Python PyTorch SQL Docker Redis\nM.Sc",
    )
    weak = parse_resume_bytes(
        "weak.txt",
        b"Bob Two\nbob@example.com\n1 year of experience\nPython HTML\n",
    )

    gaps = analyze_skill_gaps(weak, jd)
    assert "PyTorch" in gaps.missing_required_skills
    assert "SQL" in gaps.missing_required_skills
    assert "HTML" in gaps.bonus_candidate_skills
    assert gaps.recommendations

    result = screen_resumes(
        job=jd,
        resumes=[weak, strong],
        engine="hybrid",
        embedding_backend=fake_embedder,
        blind_screening=True,
        shortlist_threshold=70.0,
    )
    assert result.engine_used == "hybrid"
    assert result.matches[0].rank == 1
    assert result.matches[0].display_label == "Candidate #01"
    assert result.matches[0].is_redacted is True
    assert result.matches[0].resume.candidate_id == strong.candidate_id


@pytest.mark.unit
def test_screen_resumes_empty_and_backend_failure_fallback() -> None:
    jd = parse_job_description("Python Developer\nRequired:\n- Python\n")
    empty_res = screen_resumes(job=jd, resumes=[], engine="lexical")
    assert empty_res.matches == ()

    class BrokenBackend:
        @property
        def model_name(self) -> str:
            return "broken"

        def encode(self, texts: object) -> object:
            raise ScoringEngineError("model boom")

    resume = parse_resume_bytes("dev.txt", b"Dev User\nPython developer\n3 years of experience")
    with pytest.raises(ScoringEngineError, match="model boom"):
        screen_resumes(
            job=jd,
            resumes=[resume],
            engine="semantic",
            embedding_backend=BrokenBackend(),
        )

    auto_res = screen_resumes(
        job=jd, resumes=[resume], engine="auto", embedding_backend=BrokenBackend()
    )
    assert auto_res.engine_used == "lexical"
    assert auto_res.fallback_reason is not None
