"""Boundary-safe skill extraction and structured job description parsing."""

from __future__ import annotations

import hashlib
import re
from collections import defaultdict
from collections.abc import Iterable

from resume_screener.models import JobDescription
from resume_screener.nlp.experience_extractor import (
    extract_education_level,
    extract_min_experience_years,
)
from resume_screener.nlp.preprocessing import clean_text, extract_top_keywords
from resume_screener.nlp.taxonomy import SKILL_TAXONOMY, SkillDefinition, find_canonical_skill

_COMPILED_PATTERNS: tuple[tuple[SkillDefinition, tuple[re.Pattern[str], ...]], ...] = ()

_SHORT_DISAMBIGUATED_ALIASES: frozenset[str] = frozenset({"py", "ts", "js", "ml"})
_REQUIRED_HEADER_RE = re.compile(
    r"^\s*(?:#+\s*)?(?:required|must[\s-]?have|minimum|essential|core)"
    r"(?:\s+(?:qualifications|skills|requirements|experience))?\s*:?\s*$",
    re.IGNORECASE,
)
_PREFERRED_HEADER_RE = re.compile(
    r"^\s*(?:#+\s*)?(?:preferred|nice[\s-]?to[\s-]?have|bonus|desired|optional|"
    r"good[\s-]?to[\s-]?have)(?:\s+(?:qualifications|skills|requirements|experience))?\s*:?\s*$",
    re.IGNORECASE,
)
_OTHER_HEADER_RE = re.compile(
    r"^\s*(?:#+\s*)?(?:about|responsibilities|overview|benefits|compensation|"
    r"summary|what you)\b.*$",
    re.IGNORECASE,
)


def _compile_pattern(term: str, case_sensitive: bool) -> re.Pattern[str]:
    escaped = re.escape(term)
    flags = 0 if case_sensitive else re.IGNORECASE
    if term == "R":
        return re.compile(r"(?<![A-Za-z0-9_])R(?=\s*(?:[,;/|)]|\bprogramming\b|\blanguage\b))")
    if term == "Go":
        return re.compile(
            r"(?<![A-Za-z0-9_])Go(?=\s*(?:[,;/|)]|\bprogramming\b|\blanguage\b|\bAPI))"
        )
    if term.lower() in _SHORT_DISAMBIGUATED_ALIASES:
        return re.compile(rf"(?<![A-Za-z0-9+#]){escaped}(?![A-Za-z0-9+#])", flags=0)
    return re.compile(rf"(?<![A-Za-z0-9+#]){escaped}(?![A-Za-z0-9+#])", flags=flags)


def _get_compiled_patterns() -> tuple[tuple[SkillDefinition, tuple[re.Pattern[str], ...]], ...]:
    global _COMPILED_PATTERNS
    if not _COMPILED_PATTERNS:
        compiled: list[tuple[SkillDefinition, tuple[re.Pattern[str], ...]]] = []
        for entry in SKILL_TAXONOMY:
            terms = (entry.name, *entry.aliases)
            patterns = tuple(
                _compile_pattern(term, entry.case_sensitive and term == entry.name)
                for term in terms
            )
            compiled.append((entry, patterns))
        _COMPILED_PATTERNS = tuple(compiled)
    return _COMPILED_PATTERNS


def extract_skills_with_categories(text: str) -> tuple[tuple[str, ...], dict[str, tuple[str, ...]]]:
    """Extract canonical skills and group them by taxonomy category."""
    matched: list[str] = []
    by_category: dict[str, list[str]] = defaultdict(list)

    for entry, patterns in _get_compiled_patterns():
        if entry.name == "Airflow":
            continue  # Canonicalized under "Apache Airflow"
        if any(pattern.search(text) for pattern in patterns):
            matched.append(entry.name)
            by_category[entry.category].append(entry.name)

    sorted_matched = tuple(sorted(set(matched)))
    grouped = {cat: tuple(sorted(set(names))) for cat, names in sorted(by_category.items())}
    return sorted_matched, grouped


def extract_skills(text: str) -> tuple[str, ...]:
    """Extract sorted unique canonical skills found in free-form text."""
    skills, _ = extract_skills_with_categories(text)
    return skills


def _split_jd_sections(text: str) -> tuple[str, str]:
    """Partition job description text into (required_text, preferred_text)."""
    required_lines: list[str] = []
    preferred_lines: list[str] = []
    other_lines: list[str] = []
    current = "other"

    for line in text.splitlines():
        if _REQUIRED_HEADER_RE.match(line):
            current = "required"
            continue
        if _PREFERRED_HEADER_RE.match(line):
            current = "preferred"
            continue
        if _OTHER_HEADER_RE.match(line) and current != "other":
            current = "other"
            continue

        if current == "required":
            required_lines.append(line)
        elif current == "preferred":
            preferred_lines.append(line)
        else:
            other_lines.append(line)

    if required_lines:
        return "\n".join(required_lines), "\n".join(preferred_lines)
    return "\n".join(other_lines), "\n".join(preferred_lines)


def _infer_job_title(text: str) -> str:
    for line in text.splitlines():
        stripped = line.strip().lstrip("#").strip()
        if stripped and len(stripped) <= 90:
            return stripped
    return "Untitled Role"


def _merge_overrides(
    base_skills: tuple[str, ...],
    extra_skills: Iterable[str] | None,
) -> tuple[str, ...]:
    merged = set(base_skills)
    if extra_skills:
        for item in extra_skills:
            cleaned = item.strip()
            if cleaned:
                canonical, _ = find_canonical_skill(cleaned)
                merged.add(canonical)
    return tuple(sorted(merged))


def parse_job_description(
    text: str,
    title: str | None = None,
    extra_required_skills: Iterable[str] | None = None,
    extra_preferred_skills: Iterable[str] | None = None,
) -> JobDescription:
    """Parse raw job description text into structured requirements and metadata."""
    cleaned = clean_text(text)
    required_section, preferred_section = _split_jd_sections(text)

    required_skills, req_by_cat = extract_skills_with_categories(required_section)
    preferred_raw, pref_by_cat = extract_skills_with_categories(preferred_section)

    required_skills = _merge_overrides(required_skills, extra_required_skills)
    preferred_skills = _merge_overrides(preferred_raw, extra_preferred_skills)
    # Never list the same skill as both required and preferred.
    preferred_skills = tuple(sorted(set(preferred_skills) - set(required_skills)))

    if not required_skills:
        all_skills, all_by_cat = extract_skills_with_categories(text)
        required_skills = all_skills
        req_by_cat = all_by_cat

    categories: dict[str, str] = {}
    for cat, skills in req_by_cat.items():
        for skill in skills:
            categories[skill] = cat
    for cat, skills in pref_by_cat.items():
        for skill in skills:
            categories.setdefault(skill, cat)
    for skill in (*required_skills, *preferred_skills):
        if skill not in categories:
            _, category = find_canonical_skill(skill)
            categories[skill] = category

    resolved_title = (title or "").strip() or _infer_job_title(text)
    return JobDescription(
        title=resolved_title,
        raw_text=text,
        cleaned_text=cleaned,
        content_hash=hashlib.sha256(text.encode("utf-8")).hexdigest(),
        required_skills=required_skills,
        preferred_skills=preferred_skills,
        skill_categories=categories,
        min_experience_years=extract_min_experience_years(required_section or text),
        required_education=extract_education_level(required_section or text),
        keywords=extract_top_keywords(text, limit=25),
    )
