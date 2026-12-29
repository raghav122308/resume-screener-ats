"""Parameterized SQLite repository for screening runs, rankings, and skill-gap analytics."""

from __future__ import annotations

import sqlite3
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

from resume_screener.config import DEFAULT_REPO_ROOT
from resume_screener.exceptions import StorageError

DEFAULT_SCHEMA_PATH = DEFAULT_REPO_ROOT / "sql" / "schema.sql"


class ScreeningRepository:
    """Manage SQLite schema bootstrap and read-only analytics queries."""

    def __init__(
        self,
        database_path: Path,
        schema_path: Path = DEFAULT_SCHEMA_PATH,
    ) -> None:
        self._db_path = database_path
        self._schema_path = schema_path

    @property
    def database_path(self) -> Path:
        """Path to the backing SQLite database file."""
        return self._db_path

    @contextmanager
    def connect(self) -> Generator[sqlite3.Connection, None, None]:
        """Yield a SQLite connection with foreign keys and ``sqlite3.Row`` enabled."""
        if str(self._db_path) != ":memory:":
            self._db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self._db_path), timeout=30.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA foreign_keys = ON;")
            yield conn
        except sqlite3.Error as exc:
            conn.rollback()
            raise StorageError(f"SQLite operation failed: {exc}") from exc
        finally:
            conn.close()

    def initialize_schema(self) -> None:
        """Create tables, indexes, views, and migration entry idempotently."""
        if not self._schema_path.is_file():
            raise StorageError(f"Schema SQL file not found: {self._schema_path}")
        ddl = self._schema_path.read_text(encoding="utf-8")
        with self.connect() as conn:
            conn.executescript(ddl)
            conn.execute("PRAGMA foreign_keys = ON;")
            conn.commit()

    def fetch_recent_runs(self, limit: int = 25) -> list[dict[str, Any]]:
        """Return most recent screening runs joined with job metadata."""
        safe_limit = max(1, min(limit, 500))
        query = """
            SELECT
                r.run_id AS run_id,
                j.title AS job_title,
                r.engine_requested AS engine_requested,
                r.engine_used AS engine_used,
                r.shortlist_threshold AS shortlist_threshold,
                r.candidate_count AS candidate_count,
                r.status AS status,
                r.executed_at AS executed_at
            FROM fact_screening_runs AS r
            INNER JOIN dim_jobs AS j
                ON r.job_id = j.job_id
            ORDER BY r.executed_at DESC, r.run_id DESC
            LIMIT ?;
        """
        with self.connect() as conn:
            rows = conn.execute(query, (safe_limit,)).fetchall()
        return [dict(row) for row in rows]

    def fetch_latest_rankings(self, limit: int = 100) -> list[dict[str, Any]]:
        """Query ``vw_latest_rankings`` across tracked jobs."""
        safe_limit = max(1, min(limit, 1000))
        query = """
            SELECT
                run_id,
                job_title,
                engine_used,
                rank_position,
                candidate_label,
                education_level,
                experience_years,
                overall_score,
                required_skill_score,
                lexical_score,
                semantic_score,
                matched_required_count,
                missing_required_count,
                is_shortlisted,
                executed_at
            FROM vw_latest_rankings
            ORDER BY executed_at DESC, job_title ASC, rank_position ASC
            LIMIT ?;
        """
        with self.connect() as conn:
            rows = conn.execute(query, (safe_limit,)).fetchall()
        return [dict(row) for row in rows]

    def fetch_top_skill_gaps(self, limit: int = 20) -> list[dict[str, Any]]:
        """Return required skills with highest cohort missing rates."""
        safe_limit = max(1, min(limit, 200))
        query = """
            SELECT
                skill_name,
                skill_category,
                SUM(missing_candidates) AS total_missing,
                SUM(total_evaluated) AS total_evaluated,
                ROUND(
                    100.0 * SUM(missing_candidates) / MAX(SUM(total_evaluated), 1),
                    1
                ) AS gap_rate_pct
            FROM vw_skill_gap_summary
            WHERE requirement_tier = 'required'
            GROUP BY skill_name, skill_category
            ORDER BY gap_rate_pct DESC, total_missing DESC, skill_name ASC
            LIMIT ?;
        """
        with self.connect() as conn:
            rows = conn.execute(query, (safe_limit,)).fetchall()
        return [dict(row) for row in rows]

    def fetch_audit_log(self, limit: int = 50) -> list[dict[str, Any]]:
        """Return recent ETL audit log entries."""
        safe_limit = max(1, min(limit, 500))
        query = """
            SELECT
                audit_id,
                run_id,
                pipeline_name,
                status,
                rows_loaded,
                duration_ms,
                error_message,
                recorded_at
            FROM etl_audit_log
            ORDER BY audit_id DESC
            LIMIT ?;
        """
        with self.connect() as conn:
            rows = conn.execute(query, (safe_limit,)).fetchall()
        return [dict(row) for row in rows]

    def fetch_table_counts(self) -> dict[str, int]:
        """Return row counts for all warehouse dimension, fact, and audit tables."""
        query = """
            SELECT 'dim_jobs' AS table_name, COUNT(*) AS cnt FROM dim_jobs
            UNION ALL
            SELECT 'dim_candidates' AS table_name, COUNT(*) AS cnt FROM dim_candidates
            UNION ALL
            SELECT 'dim_skills' AS table_name, COUNT(*) AS cnt FROM dim_skills
            UNION ALL
            SELECT 'fact_screening_runs' AS table_name, COUNT(*) AS cnt FROM fact_screening_runs
            UNION ALL
            SELECT 'fact_candidate_scores' AS table_name, COUNT(*) AS cnt FROM fact_candidate_scores
            UNION ALL
            SELECT 'fact_skill_gaps' AS table_name, COUNT(*) AS cnt FROM fact_skill_gaps
            UNION ALL
            SELECT 'etl_audit_log' AS table_name, COUNT(*) AS cnt FROM etl_audit_log;
        """
        with self.connect() as conn:
            rows = conn.execute(query).fetchall()
        return {str(row["table_name"]): int(row["cnt"]) for row in rows}
