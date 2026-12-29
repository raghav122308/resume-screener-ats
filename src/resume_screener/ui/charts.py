"""Altair visualization builders for scores, category coverage, and skill-gap heatmaps."""

from __future__ import annotations

from typing import Any

import altair as alt
import pandas as pd

from resume_screener.models import CandidateMatch, ScreeningResult


def build_score_breakdown_chart(result: ScreeningResult) -> Any:
    """Build a weighted component-contribution horizontal bar chart across candidates."""
    norm = result.weights.normalized()
    rows: list[dict[str, object]] = []
    candidate_order = [match.display_label for match in result.matches]

    for match in result.matches:
        rows.extend(
            [
                {
                    "Candidate": match.display_label,
                    "Component": "Text Similarity",
                    "Weighted Points": round(match.scores.similarity_score * norm.similarity, 2),
                },
                {
                    "Candidate": match.display_label,
                    "Component": "Required Skills",
                    "Weighted Points": round(
                        match.scores.required_skill_score * norm.required_skills, 2
                    ),
                },
                {
                    "Candidate": match.display_label,
                    "Component": "Preferred Skills",
                    "Weighted Points": round(
                        match.scores.preferred_skill_score * norm.preferred_skills, 2
                    ),
                },
                {
                    "Candidate": match.display_label,
                    "Component": "Experience Fit",
                    "Weighted Points": round(match.scores.experience_score * norm.experience, 2),
                },
                {
                    "Candidate": match.display_label,
                    "Component": "Education Fit",
                    "Weighted Points": round(match.scores.education_score * norm.education, 2),
                },
            ]
        )

    df = pd.DataFrame(rows)
    return (
        alt.Chart(df)
        .mark_bar(cornerRadiusEnd=2)
        .encode(
            y=alt.Y("Candidate:N", sort=candidate_order, title=None),
            x=alt.X("Weighted Points:Q", scale=alt.Scale(domain=[0, 100]), title="Score (0-100)"),
            color=alt.Color(
                "Component:N",
                scale=alt.Scale(
                    domain=[
                        "Text Similarity",
                        "Required Skills",
                        "Preferred Skills",
                        "Experience Fit",
                        "Education Fit",
                    ],
                    range=["#2563EB", "#0D9488", "#6366F1", "#F59E0B", "#64748B"],
                ),
            ),
            tooltip=["Candidate:N", "Component:N", "Weighted Points:Q"],
        )
        .properties(height=max(240, 48 * len(candidate_order)))
    )


def build_category_coverage_chart(match: CandidateMatch) -> Any:
    """Build a horizontal bar chart showing skill coverage % per taxonomy category."""
    rows = [
        {
            "Category": item.category,
            "Coverage %": item.coverage_pct,
            "Summary": f"{item.matched}/{item.total}",
        }
        for item in match.gaps.category_coverage
    ]
    df = pd.DataFrame(rows)
    return (
        alt.Chart(df)
        .mark_bar(color="#2563EB", cornerRadiusEnd=4)
        .encode(
            y=alt.Y("Category:N", sort="-x", title=None),
            x=alt.X("Coverage %:Q", scale=alt.Scale(domain=[0, 100]), title="Coverage (%)"),
            tooltip=["Category:N", "Coverage %:Q", "Summary:N"],
        )
        .properties(height=max(180, 38 * len(rows)))
    )


def build_skill_gap_heatmap(result: ScreeningResult) -> Any:
    """Build a candidate-by-skill matrix highlighting matched and missing JD skills."""
    skills = [
        *((skill, "Required") for skill in result.job.required_skills),
        *((skill, "Preferred") for skill in result.job.preferred_skills),
    ]
    rows: list[dict[str, str]] = []
    candidate_order = [match.display_label for match in result.matches]
    skill_order = [skill for skill, _ in skills]

    for match in result.matches:
        matched_set = set(match.gaps.matched_required_skills) | set(
            match.gaps.matched_preferred_skills
        )
        for skill, tier in skills:
            if skill in matched_set:
                status = "Matched"
            elif tier == "Required":
                status = "Missing Required"
            else:
                status = "Missing Preferred"
            rows.append(
                {
                    "Candidate": match.display_label,
                    "Skill": skill,
                    "Tier": tier,
                    "Status": status,
                }
            )

    df = pd.DataFrame(rows)
    return (
        alt.Chart(df)
        .mark_rect(stroke="#FFFFFF", strokeWidth=1.5)
        .encode(
            x=alt.X("Skill:N", sort=skill_order, title=None, axis=alt.Axis(labelAngle=-40)),
            y=alt.Y("Candidate:N", sort=candidate_order, title=None),
            color=alt.Color(
                "Status:N",
                scale=alt.Scale(
                    domain=["Matched", "Missing Preferred", "Missing Required"],
                    range=["#16A34A", "#FBBF24", "#DC2626"],
                ),
            ),
            tooltip=["Candidate:N", "Skill:N", "Tier:N", "Status:N"],
        )
        .properties(height=max(220, 42 * len(candidate_order)))
    )
