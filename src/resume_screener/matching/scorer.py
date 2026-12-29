"""Weighted ATS scoring functions and match-band classification."""

from __future__ import annotations

from resume_screener.models import (
    EducationLevel,
    EngineUsed,
    ScoreBreakdown,
    ScoringWeights,
)


def _clamp_pct(value: float) -> float:
    return round(max(0.0, min(100.0, value)), 2)


def score_skill_ratio(matched_count: int, total_count: int) -> float:
    """Return matched/total skill ratio scaled 0-100 (100 when JD lists no items)."""
    if total_count <= 0:
        return 100.0
    return _clamp_pct((matched_count / total_count) * 100.0)


def score_experience(candidate_years: float, min_required_years: float) -> float:
    """Score candidate years of experience against job minimum threshold."""
    if min_required_years <= 0.0:
        return 100.0 if candidate_years > 0.0 else 75.0
    if candidate_years >= min_required_years:
        return 100.0
    if candidate_years <= 0.0:
        return 0.0
    return _clamp_pct((candidate_years / min_required_years) * 100.0)


def score_education(candidate_level: EducationLevel, required_level: EducationLevel) -> float:
    """Score candidate degree level against required minimum degree."""
    if required_level == EducationLevel.UNSPECIFIED:
        return 100.0
    if candidate_level == EducationLevel.UNSPECIFIED:
        return 50.0
    if candidate_level.rank >= required_level.rank:
        return 100.0
    gap = required_level.rank - candidate_level.rank
    return _clamp_pct(max(25.0, 100.0 - gap * 30.0))


def get_match_band(overall_score: float) -> str:
    """Map numeric score (0-100) to human-readable match tier."""
    if overall_score >= 80.0:
        return "Strong Match"
    if overall_score >= 65.0:
        return "Good Match"
    if overall_score >= 50.0:
        return "Partial Match"
    return "Low Match"


def compute_score_breakdown(
    *,
    engine_used: EngineUsed,
    tfidf_score: float,
    bm25_score: float,
    lexical_score: float,
    semantic_score: float | None,
    matched_required: int,
    total_required: int,
    matched_preferred: int,
    total_preferred: int,
    candidate_experience: float,
    required_experience: float,
    candidate_education: EducationLevel,
    required_education: EducationLevel,
    weights: ScoringWeights,
) -> ScoreBreakdown:
    """Combine similarity, skill, experience, and education metrics into a ScoreBreakdown."""
    norm = weights.normalized()

    if engine_used == "semantic" and semantic_score is not None:
        similarity_score = _clamp_pct(semantic_score)
    elif engine_used == "hybrid" and semantic_score is not None:
        similarity_score = _clamp_pct(0.65 * semantic_score + 0.35 * lexical_score)
    else:
        similarity_score = _clamp_pct(lexical_score)

    req_score = score_skill_ratio(matched_required, total_required)
    pref_score = score_skill_ratio(matched_preferred, total_preferred)
    exp_score = score_experience(candidate_experience, required_experience)
    edu_score = score_education(candidate_education, required_education)

    overall = (
        norm.similarity * similarity_score
        + norm.required_skills * req_score
        + norm.preferred_skills * pref_score
        + norm.experience * exp_score
        + norm.education * edu_score
    )

    return ScoreBreakdown(
        overall_score=_clamp_pct(overall),
        similarity_score=similarity_score,
        semantic_score=_clamp_pct(semantic_score) if semantic_score is not None else None,
        lexical_score=_clamp_pct(lexical_score),
        tfidf_score=_clamp_pct(tfidf_score),
        bm25_score=_clamp_pct(bm25_score),
        required_skill_score=req_score,
        preferred_skill_score=pref_score,
        experience_score=exp_score,
        education_score=edu_score,
    )
