# SQLite Warehouse & Data-Quality Checks

To track screening consistency, recruiter shortlisting rates, and cohort skill bottlenecks over time, the project includes a lightweight star-inspired SQLite audit warehouse (`sql/schema.sql`).

## Schema

- **Dimensions:** `dim_jobs`, `dim_candidates`, `dim_skills`
- **Facts:** `fact_screening_runs`, `fact_candidate_scores`, `fact_skill_gaps`
- **Governance:** `schema_migrations`, `etl_audit_log`
- **Analytical Views:**
  - `vw_latest_rankings` — latest completed ranking snapshot per job using `ROW_NUMBER()`
  - `vw_skill_gap_summary` — matched vs missing candidate counts and gap rate % per skill and tier

## Privacy by Design

Dimension keys use SHA-256 content hashes (`job_hash`, `candidate_hash`). Raw resume text, emails, phone numbers, and URLs are never written to the database. When Blind Screening is active, `display_label` stores anonymized identifiers (`Candidate #01`, etc.).

## Idempotent ETL

`load_screening_result()` executes inside a single SQLite transaction with `PRAGMA foreign_keys = ON`. Re-loading the same `run_id` safely replaces that run's fact rows without duplicating dimension entries and records `STARTED` → `SUCCEEDED` / `FAILED` telemetry in `etl_audit_log`.

## Automated SQL Validation Checks (`sql/validation_checks.sql`)

| Check Name | Invariant Verified |
| --- | --- |
| `null_critical_scores` | No NULL values in core score or rank columns |
| `score_out_of_range` | All component scores strictly within `[0, 100]` |
| `rank_continuity_gap` | Ranks per run are contiguous `1..N` |
| `duplicate_candidate_per_run` | Each candidate appears at most once per run |
| `orphan_fact_candidate_scores` | Every score row references a valid run and candidate |
| `orphan_fact_skill_gaps` | Every gap row references a valid run, candidate, and skill |
| `invalid_skill_gap_status` | Tiers in `('required','preferred')` and statuses in `('matched','missing')` |
| `negative_experience_years` | Experience years are non-negative |
| `empty_job_hash_or_title` | Non-blank job hash and title |
| `completed_run_without_scores` | Every `COMPLETED` run contains at least one candidate score |

Run all checks locally or in CI:

```bash
python scripts/run_dwh_checks.py --output reports/dwh_report.json
sqlfluff lint sql
```
