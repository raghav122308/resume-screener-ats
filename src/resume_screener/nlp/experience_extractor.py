"""Experience duration and education level extraction utilities."""

from __future__ import annotations

import re
from datetime import UTC, datetime

from resume_screener.models import EducationLevel

_MONTHS: dict[str, int] = {
    "jan": 1,
    "january": 1,
    "feb": 2,
    "february": 2,
    "mar": 3,
    "march": 3,
    "apr": 4,
    "april": 4,
    "may": 5,
    "jun": 6,
    "june": 6,
    "jul": 7,
    "july": 7,
    "aug": 8,
    "august": 8,
    "sep": 9,
    "sept": 9,
    "september": 9,
    "oct": 10,
    "october": 10,
    "nov": 11,
    "november": 11,
    "dec": 12,
    "december": 12,
}

_EXPLICIT_YEARS_RE = re.compile(
    r"\b(\d{1,2}(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)(?:\s+of)?(?:\s+\w+){0,3}\s+experience\b",
    re.IGNORECASE,
)
_MIN_YEARS_RE = re.compile(
    r"\b(\d{1,2}(?:\.\d+)?)\s*\+?\s*(?:years?|yrs?)\b",
    re.IGNORECASE,
)
_DATE_RANGE_RE = re.compile(
    r"\b(?P<sm>[A-Za-z]{3,9})?\s*(?P<sy>19\d{2}|20\d{2})\s*(?:-|\u2013|\u2014|to)\s*"
    r"(?:(?P<present>present|current|now)|(?P<em>[A-Za-z]{3,9})?\s*(?P<ey>19\d{2}|20\d{2}))\b",
    re.IGNORECASE,
)

_EDU_PATTERNS: tuple[tuple[EducationLevel, re.Pattern[str]], ...] = (
    (
        EducationLevel.PHD,
        re.compile(r"\b(?:ph\.?\s*d\.?|doctorate|doctor of philosophy)\b", re.IGNORECASE),
    ),
    (
        EducationLevel.MASTER,
        re.compile(
            r"\b(?:master(?:'s|\s+of)?|m\.?\s*sc\.?|m\.?\s*tech\.?|m\.?\s*s\.?|mba|m\.?\s*e\.?)\b",
            re.IGNORECASE,
        ),
    ),
    (
        EducationLevel.BACHELOR,
        re.compile(
            r"\b(?:bachelor(?:'s|\s+of)?|b\.?\s*tech\.?|b\.?\s*sc\.?|"
            r"b\.?\s*e\.?|b\.?\s*s\.?|bca)\b",
            re.IGNORECASE,
        ),
    ),
    (
        EducationLevel.DIPLOMA,
        re.compile(r"\b(?:associate(?:'s|\s+degree)?|diploma)\b", re.IGNORECASE),
    ),
)


def _merge_intervals(intervals: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Merge overlapping month intervals so concurrent jobs are never double-counted."""
    if not intervals:
        return []
    ordered = sorted(intervals)
    merged: list[tuple[int, int]] = [ordered[0]]
    for start, end in ordered[1:]:
        prev_start, prev_end = merged[-1]
        if start <= prev_end:
            merged[-1] = (prev_start, max(prev_end, end))
        else:
            merged.append((start, end))
    return merged


def _month_index(year: int, month: int) -> int:
    return year * 12 + (month - 1)


def _extract_date_span_years(text: str, reference_date: datetime | None = None) -> float:
    now = reference_date or datetime.now(UTC)
    max_month = _month_index(now.year, now.month)
    intervals: list[tuple[int, int]] = []

    for match in _DATE_RANGE_RE.finditer(text):
        start_year = int(match.group("sy"))
        start_month_name = (match.group("sm") or "").lower()
        start_month = _MONTHS.get(start_month_name, 1)

        if match.group("present"):
            end_year, end_month = now.year, now.month
        else:
            end_year = int(match.group("ey"))
            end_month_name = (match.group("em") or "").lower()
            end_month = _MONTHS.get(end_month_name, 12)

        start_idx = _month_index(start_year, start_month)
        end_idx = min(_month_index(end_year, end_month) + 1, max_month + 1)
        span_months = end_idx - start_idx
        # Ignore implausibly long spans (e.g., typo or historical ranges) or inverted spans.
        if 1 <= span_months <= 480:
            intervals.append((start_idx, end_idx))

    merged = _merge_intervals(intervals)
    total_months = sum(end - start for start, end in merged)
    return round(total_months / 12.0, 1)


def extract_experience_years(text: str, reference_date: datetime | None = None) -> float:
    """Estimate total candidate experience in years from explicit mentions or date ranges."""
    explicit_values = [
        float(match.group(1))
        for match in _EXPLICIT_YEARS_RE.finditer(text)
        if 0.0 <= float(match.group(1)) <= 45.0
    ]
    explicit_years = max(explicit_values, default=0.0)
    span_years = _extract_date_span_years(text, reference_date=reference_date)
    return round(max(explicit_years, span_years), 1)


def extract_min_experience_years(text: str) -> float:
    """Extract minimum required years of experience stated in a job description."""
    explicit = [
        float(match.group(1))
        for match in _MIN_YEARS_RE.finditer(text)
        if 0.0 <= float(match.group(1)) <= 30.0
    ]
    return round(min(explicit), 1) if explicit else 0.0


def extract_education_level(text: str) -> EducationLevel:
    """Detect highest education degree mentioned in text."""
    for level, pattern in _EDU_PATTERNS:
        if pattern.search(text):
            return level
    return EducationLevel.UNSPECIFIED
