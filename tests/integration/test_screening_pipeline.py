"""Integration tests validating end-to-end resume matching across synthetic roles."""

from __future__ import annotations

import pytest

from resume_screener.matching import screen_resumes
from resume_screener.nlp import parse_job_description
from resume_screener.parsers import parse_resume_path
from tests.conftest import SAMPLE_JD_DIR, SAMPLE_RESUMES_DIR


@pytest.mark.integration
@pytest.mark.parametrize(
    ("jd_file", "expected_top_candidate"),
    [
        ("senior_nlp_engineer.txt", "Priya Nair"),
        ("data_analytics_engineer.txt", "Meera Iyer"),
        ("fullstack_python_developer.txt", "Kabir Verma"),
    ],
)
def test_sample_roles_rank_best_fit_first(jd_file: str, expected_top_candidate: str) -> None:
    resumes = [
        parse_resume_path(path, allowed_root=SAMPLE_RESUMES_DIR)
        for path in sorted(SAMPLE_RESUMES_DIR.glob("*.txt"))
    ]
    jd_text = (SAMPLE_JD_DIR / jd_file).read_text(encoding="utf-8")
    job = parse_job_description(jd_text)

    result = screen_resumes(job=job, resumes=resumes, engine="lexical")
    assert len(result.matches) == 5
    assert result.matches[0].rank == 1
    assert result.matches[0].display_label == expected_top_candidate
    assert result.matches[0].scores.overall_score > result.matches[-1].scores.overall_score
    assert [m.rank for m in result.matches] == [1, 2, 3, 4, 5]
