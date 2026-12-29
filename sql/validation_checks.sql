-- Data-quality validation assertions for the Resume Screener warehouse.
-- Every query returns a single row: (check_name, violation_count).
-- A check PASSES strictly when violation_count = 0.

-- CHECK: null_critical_scores
SELECT
    'null_critical_scores' AS check_name,
    COUNT(*) AS violation_count
FROM fact_candidate_scores AS s
WHERE
    s.overall_score IS NULL
    OR s.lexical_score IS NULL
    OR s.required_skill_score IS NULL
    OR s.preferred_skill_score IS NULL
    OR s.experience_score IS NULL
    OR s.education_score IS NULL
    OR s.rank_position IS NULL;

-- CHECK: score_out_of_range
SELECT
    'score_out_of_range' AS check_name,
    COUNT(*) AS violation_count
FROM fact_candidate_scores AS s
WHERE
    s.overall_score < 0.0
    OR s.overall_score > 100.0
    OR s.lexical_score < 0.0
    OR s.lexical_score > 100.0
    OR (s.semantic_score IS NOT NULL AND (s.semantic_score < 0.0 OR s.semantic_score > 100.0))
    OR s.required_skill_score < 0.0
    OR s.required_skill_score > 100.0
    OR s.preferred_skill_score < 0.0
    OR s.preferred_skill_score > 100.0
    OR s.experience_score < 0.0
    OR s.experience_score > 100.0
    OR s.education_score < 0.0
    OR s.education_score > 100.0;

-- CHECK: rank_continuity_gap
SELECT
    'rank_continuity_gap' AS check_name,
    COUNT(*) AS violation_count
FROM (
    SELECT
        s.run_id AS run_id,
        COUNT(*) AS score_rows,
        MIN(s.rank_position) AS min_rank,
        MAX(s.rank_position) AS max_rank
    FROM fact_candidate_scores AS s
    GROUP BY s.run_id
    HAVING MIN(s.rank_position) != 1 OR MAX(s.rank_position) != COUNT(*)
) AS bad_ranks;

-- CHECK: duplicate_candidate_per_run
SELECT
    'duplicate_candidate_per_run' AS check_name,
    COUNT(*) AS violation_count
FROM (
    SELECT
        s.run_id AS run_id,
        s.candidate_id AS candidate_id,
        COUNT(*) AS row_count
    FROM fact_candidate_scores AS s
    GROUP BY s.run_id, s.candidate_id
    HAVING COUNT(*) > 1
) AS dupes;

-- CHECK: orphan_fact_candidate_scores
SELECT
    'orphan_fact_candidate_scores' AS check_name,
    COUNT(*) AS violation_count
FROM fact_candidate_scores AS s
LEFT JOIN fact_screening_runs AS r
    ON s.run_id = r.run_id
LEFT JOIN dim_candidates AS c
    ON s.candidate_id = c.candidate_id
WHERE r.run_id IS NULL OR c.candidate_id IS NULL;

-- CHECK: orphan_fact_skill_gaps
SELECT
    'orphan_fact_skill_gaps' AS check_name,
    COUNT(*) AS violation_count
FROM fact_skill_gaps AS g
LEFT JOIN fact_screening_runs AS r
    ON g.run_id = r.run_id
LEFT JOIN dim_candidates AS c
    ON g.candidate_id = c.candidate_id
LEFT JOIN dim_skills AS sk
    ON g.skill_id = sk.skill_id
WHERE r.run_id IS NULL OR c.candidate_id IS NULL OR sk.skill_id IS NULL;

-- CHECK: invalid_skill_gap_status
SELECT
    'invalid_skill_gap_status' AS check_name,
    COUNT(*) AS violation_count
FROM fact_skill_gaps AS g
WHERE
    g.requirement_tier NOT IN ('required', 'preferred')
    OR g.match_status NOT IN ('matched', 'missing');

-- CHECK: negative_experience_years
SELECT
    'negative_experience_years' AS check_name,
    COUNT(*) AS violation_count
FROM dim_candidates AS c
WHERE c.experience_years < 0.0;

-- CHECK: empty_job_hash_or_title
SELECT
    'empty_job_hash_or_title' AS check_name,
    COUNT(*) AS violation_count
FROM dim_jobs AS j
WHERE
    LENGTH(TRIM(j.job_hash)) = 0
    OR LENGTH(TRIM(j.title)) = 0;

-- CHECK: completed_run_without_scores
SELECT
    'completed_run_without_scores' AS check_name,
    COUNT(*) AS violation_count
FROM (
    SELECT
        r.run_id AS run_id
    FROM fact_screening_runs AS r
    LEFT JOIN fact_candidate_scores AS s
        ON r.run_id = s.run_id
    WHERE r.status = 'COMPLETED'
    GROUP BY r.run_id
    HAVING COUNT(s.score_id) = 0
) AS empty_runs;
