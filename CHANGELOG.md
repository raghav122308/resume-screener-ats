# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-29

### Added

- Modular `src/resume_screener/` architecture with Pydantic domain models and environment-driven configuration.
- Safe resume parsing for `.pdf` (`pypdf` + `PyMuPDF` fallback), `.docx` (`python-docx` with zip-bomb and traversal guards), and `.txt`/`.md`.
- NLP preprocessing, 120+ canonical skill taxonomy with aliases and boundary-safe matching, experience-span merging, and education extraction.
- Pluggable similarity engines: `lexical` (TF-IDF + BM25Plus), `semantic` (`sentence-transformers` with injectable backend protocol), and `hybrid`.
- Candidate ranking, required/preferred skill-gap analysis, category coverage, and actionable recommendations.
- Optional Blind Screening (PII redaction) mode across UI, exports, and audit warehouse.
- SQLite star-inspired audit warehouse (`sql/schema.sql`), idempotent ETL loader, analytical views (`sql/analytics.sql`), and 10 automated SQL data-quality checks (`sql/validation_checks.sql`).
- Interactive 4-tab Streamlit UI (`app.py`) with Altair score-breakdown and skill-gap heatmap charts, plus formula-injection-safe CSV/JSON exports.
- Command-line interface (`resume-screener`) for batch screening, JSON/CSV output, and DWH data-quality verification.
- Unit, integration, and Streamlit `AppTest` end-to-end test suite, GitHub Actions CI, CodeQL workflow, Dependabot, pre-commit hooks, Dockerfile, and devcontainer.
