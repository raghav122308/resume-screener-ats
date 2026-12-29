"""Skill-gap diagnostics, category coverage, and actionable recommendations."""

from __future__ import annotations

from collections import defaultdict

from resume_screener.models import CategoryCoverage, JobDescription, ParsedResume, SkillGapReport
from resume_screener.nlp.preprocessing import tokenize


def analyze_skill_gaps(resume: ParsedResume, job: JobDescription) -> SkillGapReport:
    """Compare candidate skills and keywords against a structured job description."""
    resume_skill_set = set(resume.skills)
    required_set = set(job.required_skills)
    preferred_set = set(job.preferred_skills)

    matched_required = tuple(sorted(required_set & resume_skill_set))
    missing_required = tuple(sorted(required_set - resume_skill_set))
    matched_preferred = tuple(sorted(preferred_set & resume_skill_set))
    missing_preferred = tuple(sorted(preferred_set - resume_skill_set))
    bonus_skills = tuple(sorted(resume_skill_set - required_set - preferred_set))

    resume_tokens = set(tokenize(resume.cleaned_text, remove_stopwords=True))
    matched_keywords = tuple(kw for kw in job.keywords if kw in resume_tokens)
    missing_keywords = tuple(kw for kw in job.keywords if kw not in resume_tokens)

    # Category-level coverage across required + preferred JD skills.
    cat_totals: dict[str, int] = defaultdict(int)
    cat_matched: dict[str, int] = defaultdict(int)
    for skill in (*job.required_skills, *job.preferred_skills):
        category = job.skill_categories.get(skill, "Other")
        cat_totals[category] += 1
        if skill in resume_skill_set:
            cat_matched[category] += 1

    coverage = tuple(
        CategoryCoverage(
            category=category,
            matched=cat_matched[category],
            total=total,
            coverage_pct=round((cat_matched[category] / total) * 100.0, 1),
        )
        for category, total in sorted(cat_totals.items())
        if total > 0
    )

    recommendations = _build_recommendations(
        resume=resume,
        job=job,
        missing_required=missing_required,
        missing_preferred=missing_preferred,
    )

    return SkillGapReport(
        matched_required_skills=matched_required,
        missing_required_skills=missing_required,
        matched_preferred_skills=matched_preferred,
        missing_preferred_skills=missing_preferred,
        bonus_candidate_skills=bonus_skills,
        matched_keywords=matched_keywords,
        missing_keywords=missing_keywords,
        category_coverage=coverage,
        recommendations=recommendations,
    )


def _build_recommendations(
    resume: ParsedResume,
    job: JobDescription,
    missing_required: tuple[str, ...],
    missing_preferred: tuple[str, ...],
) -> tuple[str, ...]:
    notes: list[str] = []

    if missing_required:
        preview = ", ".join(missing_required[:5])
        suffix = f" (+{len(missing_required) - 5} more)" if len(missing_required) > 5 else ""
        notes.append(f"Priority required skill gaps to verify or upskill: {preview}{suffix}.")
    else:
        notes.append("Candidate covers 100% of extracted required skills.")

    if missing_preferred:
        preview = ", ".join(missing_preferred[:4])
        notes.append(f"Preferred / bonus gaps for differentiation: {preview}.")

    if job.min_experience_years > 0.0:
        if resume.experience_years < job.min_experience_years:
            delta = round(job.min_experience_years - resume.experience_years, 1)
            notes.append(
                f"Detected experience ({resume.experience_years:.1f} yrs) is {delta:.1f} yrs below "
                f"the stated target ({job.min_experience_years:.1f} yrs)."
            )
        else:
            notes.append(
                f"Experience meets/exceeds target ({resume.experience_years:.1f} yrs vs "
                f"{job.min_experience_years:.1f} yrs required)."
            )

    if resume.warnings:
        notes.append("Document parsing warnings noted; review source formatting manually.")

    return tuple(notes)
