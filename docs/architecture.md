# Architecture Overview

## Design Principles

1. **Modular `src/` layout:** Every layer has a narrow, testable responsibility with zero business logic inside `app.py`.
2. **Protocol-driven NLP backends:** `EmbeddingBackend` decouples scoring logic from `sentence-transformers`, allowing fast deterministic tests and optional heavyweight installs.
3. **Defense-in-depth ingestion:** Uploaded resumes are treated as untrusted input and validated for extension, size, magic bytes, archive expansion ratio, path traversal, and character limits before parsing.
4. **Privacy-first analytics:** Warehouse tables store SHA-256 hashes (`job_hash`, `candidate_hash`) and optional redacted labels instead of raw resume text or unmasked emails.
5. **Reproducible quality gates:** CI enforces Ruff, SQLFluff, strict mypy, Bandit, `pip-audit`, `detect-secrets`, branch coverage ≥ 85%, SQLite DWH checks, and package builds on every push and PR.

## Component Diagram

```mermaid
flowchart TB
    subgraph Entry["Entrypoints"]
        APP["app.py (Streamlit)"]
        CLI["resume_screener.cli"]
        DWH["scripts/run_dwh_checks.py"]
    end

    subgraph UI["Presentation (ui/)"]
        PAGES["pages.py (4 tabs + sidebar)"]
        CHARTS["charts.py (Altair)"]
        COMP["components.py (HTML-escaped)"]
    end

    subgraph Core["Domain & Processing"]
        CFG["config.py (Pydantic Settings)"]
        MOD["models.py (Pydantic Models)"]
        PARS["parsers/ (security, pdf, docx, text)"]
        NLP["nlp/ (clean, taxonomy, skills, exp, embeddings, similarity)"]
        MATCH["matching/ (scorer, gap_analyzer, engine)"]
    end

    subgraph Data["Persistence & Analytics"]
        EXP["etl/exporters.py (CSV-safe, JSON)"]
        ETL["etl/pipeline.py (idempotent loader)"]
        DQ["etl/data_quality.py (10 SQL checks)"]
        REPO["storage/repository.py (SQLite)"]
        SQL["sql/ (schema, analytics, validation_checks)"]
    end

    APP --> PAGES
    PAGES --> CHARTS
    PAGES --> COMP
    PAGES --> PARS
    PAGES --> MATCH
    PAGES --> EXP
    PAGES --> ETL
    CLI --> PARS
    CLI --> MATCH
    CLI --> EXP
    CLI --> ETL
    CLI --> DQ
    DWH --> ETL
    DWH --> DQ
    PARS --> NLP
    MATCH --> NLP
    MATCH --> MOD
    ETL --> REPO
    DQ --> REPO
    REPO --> SQL
    Core --> CFG
```

## Directory Map

| Path | Responsibility |
| --- | --- |
| `src/resume_screener/config.py` | Typed `ATS_*` environment settings and safe path resolution |
| `src/resume_screener/models.py` | Immutable Pydantic domain schemas (`ParsedResume`, `JobDescription`, `ScreeningResult`, `DataQualityReport`) |
| `src/resume_screener/exceptions.py` | Application-specific exception hierarchy |
| `src/resume_screener/parsers/` | Upload sanitization, magic-byte/zip-bomb checks, PDF (`pypdf` + `PyMuPDF`), DOCX, and plain-text extractors |
| `src/resume_screener/nlp/` | Preprocessing, PII redaction, 120+ skill taxonomy, boundary-safe extractor, experience-span merging, embeddings wrapper, TF-IDF / BM25 / semantic similarity |
| `src/resume_screener/matching/` | Weighted scorer, match-band classifier, skill-gap & recommendation analyzer, screening orchestrator |
| `src/resume_screener/storage/` | Parameterized SQLite connection manager, schema bootstrap, and analytical query methods |
| `src/resume_screener/etl/` | Idempotent ETL loader, automated SQL DQ runner, formula-safe CSV and JSON exporters |
| `src/resume_screener/ui/` | Modular Streamlit views, Altair charts, and HTML-escaped UI components |
| `sql/` | Star-schema DDL + views, 10 SQL DQ assertion queries, and analytical reporting queries |
| `tests/` | Unit (`tests/unit`), integration (`tests/integration`), and Streamlit `AppTest` e2e (`tests/e2e`) suites |
