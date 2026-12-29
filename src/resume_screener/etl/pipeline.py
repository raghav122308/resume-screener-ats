"""Idempotent ETL loader pushing ``ScreeningResult`` batches into the SQLite warehouse."""

from __future__ import annotations

import logging
import sqlite3
import time

from resume_screener.exceptions import StorageError
from resume_screener.models import ScreeningResult
from resume_screener.storage.repository import ScreeningRepository

_PIPELINE_NAME = "screening_result_to_sqlite"
logger = logging.getLogger(__name__)


def _upsert_job(conn: sqlite3.Connection, result: ScreeningResult) -> int:
    job = result.job
    conn.execute(
        """
        INSERT INTO dim_jobs (
            job_hash, title, required_skill_count, preferred_skill_count, min_experience_years
        )
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT (job_hash) DO UPDATE SET
            title = excluded.title,
            required_skill_count = excluded.required_skill_count,
            preferred_skill_count = excluded.preferred_skill_count,
            min_experience_years = excluded.min_experience_years;
        """,
        (
            job.content_hash,
            job.title.strip() or "Untitled Role",
            len(job.required_skills),
            len(job.preferred_skills),
            job.min_experience_years,
        ),
    )
    row = conn.execute(
        "SELECT job_id FROM dim_jobs WHERE job_hash = ?;",
        (job.content_hash,),
    ).fetchone()
    if row is None:
        raise StorageError("Failed to retrieve job_id after upsert.")
    return int(row["job_id"])


def _upsert_candidate(
    conn: sqlite3.Connection,
    candidate_hash: str,
    display_label: str,
    source_format: str,
    education_level: str,
    experience_years: float,
    is_redacted: bool,
) -> int:
    safe_label = display_label.strip() or "Candidate"
    conn.execute(
        """
        INSERT INTO dim_candidates (
            candidate_hash, display_label, source_format,
            education_level, experience_years, is_redacted
        )
        VALUES (?, ?, ?, ?, ?, ?)
        ON CONFLICT (candidate_hash) DO UPDATE SET
            display_label = excluded.display_label,
            education_level = excluded.education_level,
            experience_years = excluded.experience_years,
            is_redacted = excluded.is_redacted;
        """,
        (
            candidate_hash,
            safe_label,
            source_format,
            education_level,
            max(0.0, experience_years),
            1 if is_redacted else 0,
        ),
    )
    row = conn.execute(
        "SELECT candidate_id FROM dim_candidates WHERE candidate_hash = ?;",
        (candidate_hash,),
    ).fetchone()
    if row is None:
        raise StorageError("Failed to retrieve candidate_id after upsert.")
    return int(row["candidate_id"])


def _upsert_skill(conn: sqlite3.Connection, skill_name: str, category: str) -> int:
    safe_name = skill_name.strip()
    safe_cat = category.strip() or "Other"
    conn.execute(
        """
        INSERT INTO dim_skills (skill_name, category)
        VALUES (?, ?)
        ON CONFLICT (skill_name) DO UPDATE SET
            category = excluded.category;
        """,
        (safe_name, safe_cat),
    )
    row = conn.execute(
        "SELECT skill_id FROM dim_skills WHERE skill_name = ?;",
        (safe_name,),
    ).fetchone()
    if row is None:
        raise StorageError("Failed to retrieve skill_id after upsert.")
    return int(row["skill_id"])


def load_screening_result(
    repository: ScreeningRepository,
    result: ScreeningResult,
) -> int:
    """Persist a screening run idempotently into the SQLite star-schema warehouse.

    Re-running with the same ``run_id`` cleanly replaces that run's fact rows inside a
    single transaction while keeping dimensions normalized and recording an audit row.

    Returns:
        Total number of fact rows written (scores + skill-gap rows).
    """
    started = time.perf_counter()
    repository.initialize_schema()

    rows_loaded = 0
    try:
        with repository.connect() as conn:
            conn.execute(
                """
                INSERT INTO etl_audit_log (run_id, pipeline_name, status, rows_loaded, duration_ms)
                VALUES (?, ?, 'STARTED', 0, 0);
                """,
                (result.run_id, _PIPELINE_NAME),
            )

            job_id = _upsert_job(conn, result)

            # Clear prior fact rows if reloading the same run_id (idempotent rerun).
            conn.execute("DELETE FROM fact_skill_gaps WHERE run_id = ?;", (result.run_id,))
            conn.execute("DELETE FROM fact_candidate_scores WHERE run_id = ?;", (result.run_id,))

            run_status = "COMPLETED" if result.matches else "FAILED"
            conn.execute(
                """
                INSERT INTO fact_screening_runs (
                    run_id, job_id, engine_requested, engine_used,
                    shortlist_threshold, candidate_count, status, executed_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT (run_id) DO UPDATE SET
                    job_id = excluded.job_id,
                    engine_requested = excluded.engine_requested,
                    engine_used = excluded.engine_used,
                    shortlist_threshold = excluded.shortlist_threshold,
                    candidate_count = excluded.candidate_count,
                    status = excluded.status,
                    executed_at = excluded.executed_at;
                """,
                (
                    result.run_id,
                    job_id,
                    result.engine_requested,
                    result.engine_used,
                    result.shortlist_threshold,
                    len(result.matches),
                    run_status,
                    result.executed_at,
                ),
            )

            for match in result.matches:
                # Hash candidate key when blind screening is active so raw names never persist.
                stored_label = (
                    f"Candidate #{match.rank:02d}"
                    if match.is_redacted
                    else match.display_label
                )
                cand_id = _upsert_candidate(
                    conn=conn,
                    candidate_hash=match.resume.content_hash,
                    display_label=stored_label,
                    source_format=match.resume.source_format,
                    education_level=match.resume.education_level.value,
                    experience_years=match.resume.experience_years,
                    is_redacted=match.is_redacted,
                )

                conn.execute(
                    """
                    INSERT INTO fact_candidate_scores (
                        run_id, candidate_id, rank_position, overall_score, semantic_score,
                        lexical_score, required_skill_score, preferred_skill_score,
                        experience_score, education_score, is_shortlisted,
                        matched_required_count, missing_required_count
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        result.run_id,
                        cand_id,
                        match.rank,
                        match.scores.overall_score,
                        match.scores.semantic_score,
                        match.scores.lexical_score,
                        match.scores.required_skill_score,
                        match.scores.preferred_skill_score,
                        match.scores.experience_score,
                        match.scores.education_score,
                        1 if match.is_shortlisted else 0,
                        len(match.gaps.matched_required_skills),
                        len(match.gaps.missing_required_skills),
                    ),
                )
                rows_loaded += 1

                skill_rows = (
                    *(
                        (skill, "required", "matched")
                        for skill in match.gaps.matched_required_skills
                    ),
                    *(
                        (skill, "required", "missing")
                        for skill in match.gaps.missing_required_skills
                    ),
                    *(
                        (skill, "preferred", "matched")
                        for skill in match.gaps.matched_preferred_skills
                    ),
                    *(
                        (skill, "preferred", "missing")
                        for skill in match.gaps.missing_preferred_skills
                    ),
                )
                for skill_name, tier, status in skill_rows:
                    category = result.job.skill_categories.get(skill_name, "Other")
                    skill_id = _upsert_skill(conn, skill_name, category)
                    conn.execute(
                        """
                        INSERT INTO fact_skill_gaps (
                            run_id, candidate_id, skill_id, requirement_tier, match_status
                        )
                        VALUES (?, ?, ?, ?, ?);
                        """,
                        (result.run_id, cand_id, skill_id, tier, status),
                    )
                    rows_loaded += 1

            elapsed_ms = int((time.perf_counter() - started) * 1000)
            conn.execute(
                """
                INSERT INTO etl_audit_log (run_id, pipeline_name, status, rows_loaded, duration_ms)
                VALUES (?, ?, 'SUCCEEDED', ?, ?);
                """,
                (result.run_id, _PIPELINE_NAME, rows_loaded, elapsed_ms),
            )
            conn.commit()
    except Exception as exc:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        try:
            with repository.connect() as conn:
                conn.execute(
                    """
                    INSERT INTO etl_audit_log (
                        run_id, pipeline_name, status, rows_loaded, duration_ms, error_message
                    )
                    VALUES (?, ?, 'FAILED', 0, ?, ?);
                    """,
                    (result.run_id, _PIPELINE_NAME, elapsed_ms, str(exc)[:500]),
                )
                conn.commit()
        except StorageError as log_exc:
            logger.debug("Could not persist ETL failure audit entry: %s", log_exc)
        raise

    return rows_loaded
