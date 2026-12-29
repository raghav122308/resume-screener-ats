param(
    [Parameter(Position = 0)]
    [ValidateSet("install", "install-semantic", "dev", "run", "cli", "lint", "format", "format-check", "typecheck", "security", "sql-lint", "dwh-check", "test", "test-e2e", "coverage", "build", "all")]
    [string]$Task = "all"
)

$ErrorActionPreference = "Stop"

function Invoke-Step {
    param([string]$Label, [scriptblock]$Action)
    Write-Host "`n==> $Label" -ForegroundColor Cyan
    & $Action
    if ($LASTEXITCODE -ne 0) {
        throw "Step '$Label' failed with exit code $LASTEXITCODE"
    }
}

switch ($Task) {
    "install" {
        Invoke-Step "Install build tools" { python -m pip install --upgrade pip setuptools wheel }
        Invoke-Step "Install core dependencies" { python -m pip install -r requirements.txt }
        Invoke-Step "Install package editable" { python -m pip install --no-deps --no-build-isolation -e . }
    }
    "install-semantic" {
        Invoke-Step "Install optional semantic backend" { python -m pip install -r requirements-semantic.txt }
    }
    "dev" {
        Invoke-Step "Install build tools" { python -m pip install --upgrade pip setuptools wheel }
        Invoke-Step "Install core + dev dependencies" { python -m pip install -r requirements.txt -r requirements-dev.txt }
        Invoke-Step "Install package editable" { python -m pip install --no-deps --no-build-isolation -e . }
    }
    "run" {
        Invoke-Step "Launch Streamlit UI" { streamlit run app.py }
    }
    "cli" {
        Invoke-Step "Run sample CLI screening" {
            python -m resume_screener.cli screen `
                --jd sample_data/job_descriptions/senior_nlp_engineer.txt `
                --resumes sample_data/resumes `
                --engine auto
        }
    }
    "lint" {
        Invoke-Step "Ruff lint" { python -m ruff check src tests scripts app.py }
    }
    "format" {
        Invoke-Step "Ruff format" { python -m ruff format src tests scripts app.py }
    }
    "format-check" {
        Invoke-Step "Ruff format check" { python -m ruff format --check src tests scripts app.py }
    }
    "typecheck" {
        Invoke-Step "Mypy strict check" { python -m mypy src }
    }
    "security" {
        Invoke-Step "Bandit SAST" { python -m bandit -c pyproject.toml -r src app.py scripts }
        Invoke-Step "pip-audit" { python -m pip_audit -r requirements.txt }
    }
    "sql-lint" {
        Invoke-Step "SQLFluff lint" { python -m sqlfluff lint sql }
    }
    "dwh-check" {
        Invoke-Step "DWH ETL & data-quality checks" { python scripts/run_dwh_checks.py }
    }
    "test" {
        Invoke-Step "Run pytest" { pytest }
    }
    "test-e2e" {
        Invoke-Step "Run e2e AppTest" { pytest -m e2e }
    }
    "coverage" {
        Invoke-Step "Run pytest with coverage" { pytest --cov=resume_screener --cov-report=term-missing --cov-report=xml --cov-fail-under=85 }
    }
    "build" {
        Invoke-Step "Build package" { python -m build }
    }
    "all" {
        Invoke-Step "Ruff lint" { python -m ruff check src tests scripts app.py }
        Invoke-Step "Ruff format check" { python -m ruff format --check src tests scripts app.py }
        Invoke-Step "Mypy strict check" { python -m mypy src }
        Invoke-Step "Bandit SAST" { python -m bandit -c pyproject.toml -r src app.py scripts }
        Invoke-Step "SQLFluff lint" { python -m sqlfluff lint sql }
        Invoke-Step "DWH ETL & data-quality checks" { python scripts/run_dwh_checks.py }
        Invoke-Step "Run pytest with coverage" { pytest --cov=resume_screener --cov-report=term-missing --cov-fail-under=85 }
    }
}
