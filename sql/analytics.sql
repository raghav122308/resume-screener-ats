-- Analytical queries for Resume Screener & ATS Matcher reporting.

-- 1. Latest candidate leaderboard across all jobs
SELECT
    lr.job_title AS job_title,
    lr.rank_position AS rank_position,
    lr.candidate_label AS candidate_label,
    lr.overall_score AS overall_score,
    lr.required_skill_score AS required_skill_score,
    lr.engine_used AS engine_used,
    lr.is_shortlisted AS is_shortlisted
FROM vw_latest_rankings AS lr
ORDER BY lr.executed_at DESC, lr.job_title ASC, lr.rank_position ASC;

-- 2. Score-band distribution across screening runs
SELECT
    CASE
        WHEN s.overall_score >= 80.0 THEN 'Strong Match (80-100)'
        WHEN s.overall_score >= 65.0 THEN 'Good Match (65-79)'
        WHEN s.overall_score >= 50.0 THEN 'Partial Match (50-64)'
        ELSE 'Low Match (<50)'
    END AS score_band,
    COUNT(*) AS candidate_count,
    ROUND(AVG(s.required_skill_score), 1) AS avg_required_skill_score
FROM fact_candidate_scores AS s
GROUP BY score_band
ORDER BY candidate_count DESC;

-- 3. Top required skill gaps across all evaluated roles
SELECT
    g.skill_name AS skill_name,
    g.skill_category AS skill_category,
    SUM(g.missing_candidates) AS total_missing,
    SUM(g.total_evaluated) AS total_evaluated,
    ROUND(100.0 * SUM(g.missing_candidates) / SUM(g.total_evaluated), 1) AS overall_gap_pct
FROM vw_skill_gap_summary AS g
WHERE g.requirement_tier = 'required'
GROUP BY g.skill_name, g.skill_category
ORDER BY overall_gap_pct DESC, total_missing DESC
LIMIT 15;

-- 4. Engine performance comparison
SELECT
    r.engine_used AS engine_used,
    COUNT(DISTINCT r.run_id) AS run_count,
    ROUND(AVG(s.overall_score), 2) AS avg_overall_score,
    ROUND(AVG(s.is_shortlisted) * 100.0, 1) AS shortlist_rate_pct
FROM fact_screening_runs AS r
INNER JOIN fact_candidate_scores AS s
    ON r.run_id = s.run_id
WHERE r.status = 'COMPLETED'
GROUP BY r.engine_used
ORDER BY run_count DESC;
