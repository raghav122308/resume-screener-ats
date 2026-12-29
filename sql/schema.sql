-- Resume Screener & ATS Matcher: SQLite Analytics & Audit Warehouse Schema
-- Stores hashed candidate/job keys, screening runs, component scores, skill gaps,
-- and ETL audit telemetry without storing raw resume text or unmasked PII.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_migrations (
    version TEXT PRIMARY KEY,
    applied_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP)
);

CREATE TABLE IF NOT EXISTS dim_jobs (
    job_id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_hash TEXT NOT NULL UNIQUE,
    title TEXT NOT NULL CHECK (LENGTH(TRIM(title)) > 0),
    required_skill_count INTEGER NOT NULL DEFAULT 0 CHECK (required_skill_count >= 0),
    preferred_skill_count INTEGER NOT NULL DEFAULT 0 CHECK (preferred_skill_count >= 0),
    min_experience_years REAL NOT NULL DEFAULT 0.0 CHECK (min_experience_years >= 0.0),
    created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP)
);

CREATE TABLE IF NOT EXISTS dim_candidates (
    candidate_id INTEGER PRIMARY KEY AUTOINCREMENT,
    candidate_hash TEXT NOT NULL UNIQUE,
    display_label TEXT NOT NULL CHECK (LENGTH(TRIM(display_label)) > 0),
    source_format TEXT NOT NULL CHECK (source_format IN ('pdf', 'docx', 'txt', 'md')),
    education_level TEXT NOT NULL,
    experience_years REAL NOT NULL DEFAULT 0.0 CHECK (experience_years >= 0.0),
    is_redacted INTEGER NOT NULL DEFAULT 0 CHECK (is_redacted IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP)
);

CREATE TABLE IF NOT EXISTS dim_skills (
    skill_id INTEGER PRIMARY KEY AUTOINCREMENT,
    skill_name TEXT NOT NULL UNIQUE CHECK (LENGTH(TRIM(skill_name)) > 0),
    category TEXT NOT NULL CHECK (LENGTH(TRIM(category)) > 0)
);

CREATE TABLE IF NOT EXISTS fact_screening_runs (
    run_id TEXT PRIMARY KEY,
    job_id INTEGER NOT NULL,
    engine_requested TEXT NOT NULL CHECK (engine_requested IN ('auto', 'hybrid', 'semantic', 'lexical')),
    engine_used TEXT NOT NULL CHECK (engine_used IN ('hybrid', 'semantic', 'lexical')),
    shortlist_threshold REAL NOT NULL CHECK (shortlist_threshold BETWEEN 0.0 AND 100.0),
    candidate_count INTEGER NOT NULL DEFAULT 0 CHECK (candidate_count >= 0),
    status TEXT NOT NULL CHECK (status IN ('STARTED', 'COMPLETED', 'FAILED')),
    executed_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP),
    FOREIGN KEY (job_id) REFERENCES dim_jobs (job_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS fact_candidate_scores (
    score_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    candidate_id INTEGER NOT NULL,
    rank_position INTEGER NOT NULL CHECK (rank_position >= 1),
    overall_score REAL NOT NULL CHECK (overall_score BETWEEN 0.0 AND 100.0),
    semantic_score REAL CHECK (semantic_score IS NULL OR semantic_score BETWEEN 0.0 AND 100.0),
    lexical_score REAL NOT NULL CHECK (lexical_score BETWEEN 0.0 AND 100.0),
    required_skill_score REAL NOT NULL CHECK (required_skill_score BETWEEN 0.0 AND 100.0),
    preferred_skill_score REAL NOT NULL CHECK (preferred_skill_score BETWEEN 0.0 AND 100.0),
    experience_score REAL NOT NULL CHECK (experience_score BETWEEN 0.0 AND 100.0),
    education_score REAL NOT NULL CHECK (education_score BETWEEN 0.0 AND 100.0),
    is_shortlisted INTEGER NOT NULL DEFAULT 0 CHECK (is_shortlisted IN (0, 1)),
    matched_required_count INTEGER NOT NULL DEFAULT 0 CHECK (matched_required_count >= 0),
    missing_required_count INTEGER NOT NULL DEFAULT 0 CHECK (missing_required_count >= 0),
    UNIQUE (run_id, candidate_id),
    UNIQUE (run_id, rank_position),
    FOREIGN KEY (run_id) REFERENCES fact_screening_runs (run_id) ON DELETE CASCADE,
    FOREIGN KEY (candidate_id) REFERENCES dim_candidates (candidate_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS fact_skill_gaps (
    gap_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    candidate_id INTEGER NOT NULL,
    skill_id INTEGER NOT NULL,
    requirement_tier TEXT NOT NULL CHECK (requirement_tier IN ('required', 'preferred')),
    match_status TEXT NOT NULL CHECK (match_status IN ('matched', 'missing')),
    UNIQUE (run_id, candidate_id, skill_id, requirement_tier),
    FOREIGN KEY (run_id) REFERENCES fact_screening_runs (run_id) ON DELETE CASCADE,
    FOREIGN KEY (candidate_id) REFERENCES dim_candidates (candidate_id) ON DELETE CASCADE,
    FOREIGN KEY (skill_id) REFERENCES dim_skills (skill_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS etl_audit_log (
    audit_id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id TEXT NOT NULL,
    pipeline_name TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('STARTED', 'SUCCEEDED', 'FAILED')),
    rows_loaded INTEGER NOT NULL DEFAULT 0 CHECK (rows_loaded >= 0),
    duration_ms INTEGER NOT NULL DEFAULT 0 CHECK (duration_ms >= 0),
    error_message TEXT,
    recorded_at TEXT NOT NULL DEFAULT (CURRENT_TIMESTAMP)
);

CREATE INDEX IF NOT EXISTS idx_runs_job_id ON fact_screening_runs (job_id);
CREATE INDEX IF NOT EXISTS idx_scores_run_id ON fact_candidate_scores (run_id);
CREATE INDEX IF NOT EXISTS idx_scores_candidate_id ON fact_candidate_scores (candidate_id);
CREATE INDEX IF NOT EXISTS idx_gaps_run_id ON fact_skill_gaps (run_id);
CREATE INDEX IF NOT EXISTS idx_gaps_skill_id ON fact_skill_gaps (skill_id);
CREATE INDEX IF NOT EXISTS idx_audit_run_id ON etl_audit_log (run_id);

CREATE VIEW IF NOT EXISTS vw_latest_rankings AS
WITH latest_run AS (
    SELECT
        r.run_id AS run_id,
        r.job_id AS job_id,
        r.engine_used AS engine_used,
        r.shortlist_threshold AS shortlist_threshold,
        r.executed_at AS executed_at,
        ROW_NUMBER() OVER (
            PARTITION BY r.job_id
            ORDER BY r.executed_at DESC, r.run_id DESC
        ) AS recency_rank
    FROM fact_screening_runs AS r
    WHERE r.status = 'COMPLETED'
)
SELECT
    lr.run_id AS run_id,
    j.title AS job_title,
    lr.engine_used AS engine_used,
    s.rank_position AS rank_position,
    c.display_label AS candidate_label,
    c.education_level AS education_level,
    c.experience_years AS experience_years,
    s.overall_score AS overall_score,
    s.required_skill_score AS required_skill_score,
    s.lexical_score AS lexical_score,
    s.semantic_score AS semantic_score,
    s.matched_required_count AS matched_required_count,
    s.missing_required_count AS missing_required_count,
    s.is_shortlisted AS is_shortlisted,
    lr.executed_at AS executed_at
FROM latest_run AS lr
INNER JOIN dim_jobs AS j
    ON lr.job_id = j.job_id
INNER JOIN fact_candidate_scores AS s
    ON lr.run_id = s.run_id
INNER JOIN dim_candidates AS c
    ON s.candidate_id = c.candidate_id
WHERE lr.recency_rank = 1;

CREATE VIEW IF NOT EXISTS vw_skill_gap_summary AS
SELECT
    j.title AS job_title,
    g.run_id AS run_id,
    sk.skill_name AS skill_name,
    sk.category AS skill_category,
    g.requirement_tier AS requirement_tier,
    SUM(CASE WHEN g.match_status = 'matched' THEN 1 ELSE 0 END) AS matched_candidates,
    SUM(CASE WHEN g.match_status = 'missing' THEN 1 ELSE 0 END) AS missing_candidates,
    COUNT(*) AS total_evaluated,
    ROUND(
        100.0 * SUM(CASE WHEN g.match_status = 'missing' THEN 1 ELSE 0 END) / COUNT(*),
        1
    ) AS gap_rate_pct
FROM fact_skill_gaps AS g
INNER JOIN fact_screening_runs AS r
    ON g.run_id = r.run_id
INNER JOIN dim_jobs AS j
    ON r.job_id = j.job_id
INNER JOIN dim_skills AS sk
    ON g.skill_id = sk.skill_id
GROUP BY
    j.title,
    g.run_id,
    sk.skill_name,
    sk.category,
    g.requirement_tier;

INSERT OR IGNORE INTO schema_migrations (version)
VALUES ('001_initial_warehouse');
