"""Formula-injection-safe CSV and structured JSON exporters for screening results."""

from __future__ import annotations

import csv
import io
import json
from typing import Any

from resume_screener.models import ScreeningResult

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def neutralize_csv_cell(value: object) -> str:
    """Prefix spreadsheet formula triggers with a single quote (OWASP CSV defense)."""
    text = str(value)
    if text.startswith(_FORMULA_PREFIXES):
        return f"'{text}"
    return text


def result_to_records(result: ScreeningResult) -> list[dict[str, Any]]:
    """Flatten a ``ScreeningResult`` into tabular records ready for DataFrame or export."""
    records: list[dict[str, Any]] = []
    for match in result.matches:
        records.append(
            {
                "run_id": result.run_id,
                "rank": match.rank,
                "candidate": match.display_label,
                "filename": (
                    f"redacted_{match.rank:02d}.{match.resume.source_format}"
                    if match.is_redacted
                    else match.resume.filename
                ),
                "match_band": match.match_band,
                "shortlisted": "Yes" if match.is_shortlisted else "No",
                "overall_score": match.scores.overall_score,
                "similarity_score": match.scores.similarity_score,
                "semantic_score": (
                    match.scores.semantic_score
                    if match.scores.semantic_score is not None
                    else ""
                ),
                "lexical_score": match.scores.lexical_score,
                "tfidf_score": match.scores.tfidf_score,
                "bm25_score": match.scores.bm25_score,
                "required_skill_score": match.scores.required_skill_score,
                "preferred_skill_score": match.scores.preferred_skill_score,
                "experience_score": match.scores.experience_score,
                "education_score": match.scores.education_score,
                "experience_years": match.resume.experience_years,
                "education": match.resume.education_level.value,
                "matched_required_skills": ", ".join(match.gaps.matched_required_skills),
                "missing_required_skills": ", ".join(match.gaps.missing_required_skills),
                "missing_preferred_skills": ", ".join(match.gaps.missing_preferred_skills),
                "engine_used": result.engine_used,
            }
        )
    return records


def result_to_csv(result: ScreeningResult) -> str:
    """Serialize screening results to CSV with formula-injection neutralization."""
    records = result_to_records(result)
    buffer = io.StringIO()
    if not records:
        return ""
    fieldnames = list(records[0].keys())
    writer = csv.DictWriter(buffer, fieldnames=fieldnames, lineterminator="\n")
    writer.writeheader()
    for row in records:
        safe_row = {key: neutralize_csv_cell(val) for key, val in row.items()}
        writer.writerow(safe_row)
    return buffer.getvalue()


def result_to_json(result: ScreeningResult, indent: int = 2) -> str:
    """Serialize screening results to structured JSON (redacting raw text in blind mode)."""
    payload: dict[str, Any] = {
        "run_id": result.run_id,
        "executed_at": result.executed_at,
        "job_title": result.job.title,
        "engine_requested": result.engine_requested,
        "engine_used": result.engine_used,
        "embedding_model": result.embedding_model,
        "fallback_reason": result.fallback_reason,
        "shortlist_threshold": result.shortlist_threshold,
        "blind_screening": result.blind_screening,
        "required_skills": list(result.job.required_skills),
        "preferred_skills": list(result.job.preferred_skills),
        "skipped_files": [
            {"filename": name, "reason": reason} for name, reason in result.skipped_files
        ],
        "candidates": [
            {
                "rank": match.rank,
                "display_label": match.display_label,
                "candidate_id": match.resume.candidate_id,
                "match_band": match.match_band,
                "is_shortlisted": match.is_shortlisted,
                "experience_years": match.resume.experience_years,
                "education_level": match.resume.education_level.value,
                "scores": match.scores.model_dump(),
                "gaps": match.gaps.model_dump(),
            }
            for match in result.matches
        ],
    }
    return json.dumps(payload, indent=indent)
