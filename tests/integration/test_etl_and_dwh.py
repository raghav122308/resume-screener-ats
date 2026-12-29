"""Integration tests for SQLite warehouse schema, idempotent ETL, views, and DQ assertions."""

from __future__ import annotations

import pytest

from resume_screener.etl import (
    format_quality_report_markdown,
    load_screening_result,
    run_data_quality_checks,
)
from resume_screener.exceptions import DataQualityError
from resume_screener.matching import screen_resumes
from resume_screener.nlp import parse_job_description
from resume_screener.parsers import parse_resume_path
from resume_screener.storage import ScreeningRepository
from tests.conftest import SAMPLE_JD_DIR, SAMPLE_RESUMES_DIR


@pytest.mark.integration
def test_idempotent_etl_and_all_dq_checks_pass(temp_repo: ScreeningRepository) -> None:
    resumes = [
        parse_resume_path(path, allowed_root=SAMPLE_RESUMES_DIR)
        for path in sorted(SAMPLE_RESUMES_DIR.glob("*.txt"))
    ]
    jd_text = (SAMPLE_JD_DIR / "senior_nlp_engineer.txt").read_text(encoding="utf-8")
    job = parse_job_description(jd_text)
    result = screen_resumes(job=job, resumes=resumes, engine="lexical")

    first_count = load_screening_result(temp_repo, result)
    second_count = load_screening_result(temp_repo, result)
    assert first_count == second_count > 0

    counts = temp_repo.fetch_table_counts()
    assert counts["dim_jobs"] == 1
    assert counts["dim_candidates"] == 5
    assert counts["fact_screening_runs"] == 1
    assert counts["fact_candidate_scores"] == 5

    rankings = temp_repo.fetch_latest_rankings()
    assert len(rankings) == 5
    assert rankings[0]["rank_position"] == 1
    assert rankings[0]["candidate_label"] == "Priya Nair"

    gaps = temp_repo.fetch_top_skill_gaps()
    assert gaps
    assert temp_repo.fetch_recent_runs()
    assert len(temp_repo.fetch_audit_log()) >= 4

    report = run_data_quality_checks(temp_repo, raise_on_failure=True)
    assert report.all_passed
    assert len(report.checks) == 10
    md = format_quality_report_markdown(report)
    assert "PASS" in md


@pytest.mark.integration
def test_dq_checks_detect_rank_gap_and_empty_completed_run(temp_repo: ScreeningRepository) -> None:
    resumes = [
        parse_resume_path(path, allowed_root=SAMPLE_RESUMES_DIR)
        for path in sorted(SAMPLE_RESUMES_DIR.glob("*.txt"))[:2]
    ]
    jd_text = (SAMPLE_JD_DIR / "senior_nlp_engineer.txt").read_text(encoding="utf-8")
    result = screen_resumes(job=parse_job_description(jd_text), resumes=resumes, engine="lexical")
    load_screening_result(temp_repo, result)

    # Inject a rank continuity defect and an empty completed run.
    with temp_repo.connect() as conn:
        conn.execute(
            "UPDATE fact_candidate_scores SET rank_position = 5 WHERE rank_position = 2;"
        )
        conn.execute(
            """
            INSERT INTO fact_screening_runs (
                run_id, job_id, engine_requested, engine_used,
                shortlist_threshold, candidate_count, status
            )
            SELECT 'empty_run', job_id, 'lexical', 'lexical', 70.0, 0, 'COMPLETED'
            FROM dim_jobs LIMIT 1;
            """
        )
        conn.commit()

    report = run_data_quality_checks(temp_repo)
    assert not report.all_passed
    statuses = {check.check_name: check.violation_count for check in report.checks}
    assert statuses["rank_continuity_gap"] == 1
    assert statuses["completed_run_without_scores"] == 1

    with pytest.raises(DataQualityError, match="rank_continuity_gap"):
        run_data_quality_checks(temp_repo, raise_on_failure=True)
