# Resume Screener & ATS Matcher

[![CI](https://github.com/raghav122308/resume-screener-ats/actions/workflows/ci.yml/badge.svg)](https://github.com/raghav122308/resume-screener-ats/actions/workflows/ci.yml)
[![CodeQL](https://github.com/raghav122308/resume-screener-ats/actions/workflows/codeql.yml/badge.svg)](https://github.com/raghav122308/resume-screener-ats/actions/workflows/codeql.yml)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Code style: ruff](https://img.shields.io/badge/code%20style-ruff-261230.svg)](https://docs.astral.sh/ruff/)

An NLP-powered **Resume Screener & ATS Matcher** built with Python, **sentence-transformers**, **TF-IDF + BM25Plus**, **Streamlit**, and an embedded **SQLite audit & data-quality warehouse**.

It safely parses `.pdf`, `.docx`, `.txt`, and `.md` resumes, compares candidates against structured job descriptions, ranks matches transparently with configurable weights, highlights required/preferred skill gaps, supports **Blind Screening (PII redaction)**, and validates persisted analytics with automated SQL data-quality checks.

> **Privacy notice:** All sample resumes and job descriptions in `sample_data/` and `tests/` are 100% synthetic using reserved `@example.com` addresses. Do not upload real candidate resumes to public environments.

---

## Features

- **Multi-format secure parsing:** `.pdf` (`pypdf` with `PyMuPDF` fallback), `.docx` (`python-docx` with zip-bomb and path-traversal guards), `.txt`, and `.md` with magic-byte validation and size/page/character caps.
- **Dual-mode NLP similarity:**
  - **Lexical engine (default offline):** Sublinear **TF-IDF** (1–2 gram cosine similarity) blended with **BM25Plus** + query-term coverage — zero downloads, deterministic, fast.
  - **Semantic engine (optional extra):** Dense embeddings via **`sentence-transformers`** (`all-MiniLM-L6-v2` by default, configurable via `ATS_EMBEDDING_MODEL` and `ATS_EMBEDDING_LOCAL_ONLY`).
  - **Hybrid engine:** Combines semantic cosine similarity (65%) with lexical relevance (35%) plus graceful fallback in `auto` mode.
- **Skill extraction & gap analysis:** 120+ canonical skills with synonym normalization across 7 categories (`Programming`, `NLP & AI`, `Data Engineering`, `Databases & SQL`, `Web & APIs`, `MLOps & Cloud`, `Testing & Quality`), distinguishing **required** vs **preferred** skills parsed from JD sections, experience-span merging (no double-counting overlapping jobs), education alignment, and actionable recommendations.
- **Interactive 4-tab Streamlit UI:**
  1. **Screen & Rank** — KPI metrics, sortable leaderboard with progress bars, weighted score-breakdown Altair chart, formula-injection-safe CSV & JSON downloads.
  2. **Candidate Deep Dive** — HTML-escaped skill pill badges (matched / missing / bonus), category coverage chart, recommendations, and redacted/raw text preview.
  3. **Skill Gap Matrix** — Candidate × Skill Altair heatmap and cohort gap-frequency table.
  4. **History & Data Quality** — Query past screening runs stored in SQLite, inspect cross-run skill gaps, and view live SQL data-quality PASS/FAIL checks.
- **Blind Screening mode:** Masks candidate names, emails, phone numbers, and LinkedIn/GitHub URLs before display, scoring text, export, and warehouse storage.
- **CLI & DWH verification:** Batch screening via `resume-screener` CLI plus idempotent SQLite ETL pipeline, analytical views (`sql/analytics.sql`), and 10 SQL assertion checks (`sql/validation_checks.sql`).

---

## Architecture Overview

```mermaid
flowchart LR
    U["Resumes (.pdf/.docx/.txt/.md) & JD"] --> V["Validation & Security Guards"]
    V --> P["Format Parsers (pypdf/PyMuPDF, python-docx, text)"]
    P --> N["NLP Pipeline (clean, PII redact, skills, exp/edu)"]
    N --> S["Similarity Engines (TF-IDF + BM25 | sentence-transformers)"]
    S --> M["Weighted Scorer & Skill-Gap Analyzer"]
    M --> UI["Streamlit 4-Tab UI & Altair Charts"]
    M --> CLI["CLI / Safe CSV & JSON Exports"]
    M --> ETL["Idempotent ETL Pipeline"]
    ETL --> DB[("SQLite Star-Schema Warehouse")]
    DB --> DQ["10 SQL Data-Quality Checks"]
```

Detailed module boundaries and security controls live in [docs/architecture.md](docs/architecture.md).

---

## Quickstart

### 1. Clone & Install

**Windows (PowerShell):**

```powershell
git clone https://github.com/raghav122308/resume-screener-ats.git
cd resume-screener-ats
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install --no-deps --no-build-isolation -e .
```

**Linux / macOS:**

```bash
git clone https://github.com/raghav122308/resume-screener-ats.git
cd resume-screener-ats
python -m venv .venv
source .venv/bin/activate
make install
```

Optional dense semantic backend (`sentence-transformers` + `PyTorch`):

```bash
pip install -r requirements-semantic.txt
```

Optional environment configuration:

```bash
cp .env.example .env
```

### 2. Run the Streamlit Web App

```bash
streamlit run app.py
```

Open the local URL printed by Streamlit (default `http://localhost:8501`). The app loads synthetic sample resumes and three job descriptions out of the box, or switch to **Upload Files** in the sidebar.

### 3. Run the CLI

```bash
resume-screener screen \
  --jd sample_data/job_descriptions/senior_nlp_engineer.txt \
  --resumes sample_data/resumes \
  --engine lexical \
  --save-db data/resume_screener.db
```

Sample output:

```text
Job: Senior NLP Engineer | Engine: lexical

Rank  Candidate                  Match Band        Score    Req%  Missing Skills
-----------------------------------------------------------------------------------------------
1     Priya Nair                 Good Match         75.3    95.8  Milvus
2     Aarav Sharma               Partial Match      58.3    87.5  Embeddings, Milvus, Qdrant
3     Kabir Verma                Low Match          40.2    41.7  Embeddings, FAISS, Hugging Face, Information Retrieval
4     Meera Iyer                 Low Match          38.3    33.3  Embeddings, FAISS, FastAPI, Hugging Face
5     Rohan Gupta                Low Match          19.6    16.7  CI/CD, Docker, Embeddings, FAISS
```

Enable blind screening and JSON export:

```bash
resume-screener screen \
  --jd sample_data/job_descriptions/senior_nlp_engineer.txt \
  --resumes sample_data/resumes \
  --engine auto \
  --blind \
  --format json \
  --output reports/screening.json
```

Run SQL data-quality checks against your local warehouse:

```bash
resume-screener dwh-check --db data/resume_screener.db
```

---

## Configuration

All environment variables use the `ATS_` prefix (see [.env.example](.env.example)):

| Variable | Default | Description |
| --- | --- | --- |
| `ATS_SCORING_ENGINE` | `auto` | `auto`, `hybrid`, `semantic`, or `lexical` |
| `ATS_EMBEDDING_MODEL` | `sentence-transformers/all-MiniLM-L6-v2` | Hugging Face / sentence-transformers model |
| `ATS_EMBEDDING_LOCAL_ONLY` | `false` | Disallow runtime downloads when `true` |
| `ATS_DATABASE_PATH` | `data/resume_screener.db` | Local SQLite warehouse path |
| `ATS_MAX_FILE_SIZE_MB` | `5` | Max upload size per document |
| `ATS_MAX_RESUMES_PER_RUN` | `50` | Max resumes processed in one batch |
| `ATS_MAX_PDF_PAGES` | `25` | PDF page extraction cap |
| `ATS_SHORTLIST_THRESHOLD` | `70.0` | Minimum score (0–100) to mark shortlisted |
| `ATS_WEIGHT_SIMILARITY` | `0.40` | Text similarity weight (auto-normalized) |
| `ATS_WEIGHT_REQUIRED_SKILLS` | `0.35` | Required skills weight |
| `ATS_WEIGHT_PREFERRED_SKILLS` | `0.10` | Preferred skills weight |
| `ATS_WEIGHT_EXPERIENCE` | `0.10` | Experience fit weight |
| `ATS_WEIGHT_EDUCATION` | `0.05` | Education fit weight |
| `ATS_BLIND_SCREENING_DEFAULT` | `false` | Redact PII by default |

---

## Quality Checks, Testing & DWH Validation

Install development dependencies:

```bash
pip install -r requirements.txt -r requirements-dev.txt
pip install --no-deps --no-build-isolation -e .
```

| Command (POSIX) | Command (PowerShell) | Purpose |
| --- | --- | --- |
| `make lint` | `.\scripts\dev.ps1 lint` | Ruff lint checks |
| `make format-check` | `.\scripts\dev.ps1 format-check` | Ruff format verification |
| `make typecheck` | `.\scripts\dev.ps1 typecheck` | Strict `mypy` static typing |
| `make security` | `.\scripts\dev.ps1 security` | Bandit SAST + `pip-audit` |
| `make sql-lint` | `.\scripts\dev.ps1 sql-lint` | SQLFluff linting across `sql/` |
| `make dwh-check` | `.\scripts\dev.ps1 dwh-check` | Schema, idempotent ETL, views & 10 SQL DQ checks |
| `make coverage` | `.\scripts\dev.ps1 coverage` | Unit + integration + e2e `AppTest` (≥85% branch coverage) |
| `make build` | `.\scripts\dev.ps1 build` | Build wheel & sdist distributions |

---

## Docker

```bash
docker build -t resume-screener-ats .
docker run --rm -p 8501:8501 resume-screener-ats
```

Runs as non-root user `appuser` (UID `10001`) with a built-in Streamlit healthcheck.

---

## Documentation

- [Architecture & Module Boundaries](docs/architecture.md)
- [Local Setup (Windows / Linux / macOS)](docs/local-setup.md)
- [Scoring Methodology & NLP Engines](docs/scoring-methodology.md)
- [SQLite Warehouse & Data-Quality Checks](docs/data-quality.md)
- [Deployment Guide](docs/deployment.md)
- [Security Policy & Threat Model](SECURITY.md)
- [Contributing Guide](CONTRIBUTING.md)

---

## License

Released under the [MIT License](LICENSE). Copyright (c) 2026 Raghav Shankar (`@raghav122308`).
