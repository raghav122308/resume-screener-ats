"""Candidate scoring, skill-gap analysis, and end-to-end screening engine."""

from __future__ import annotations

from resume_screener.matching.engine import screen_resumes
from resume_screener.matching.gap_analyzer import analyze_skill_gaps
from resume_screener.matching.scorer import compute_score_breakdown, get_match_band

__all__ = [
    "analyze_skill_gaps",
    "compute_score_breakdown",
    "get_match_band",
    "screen_resumes",
]
