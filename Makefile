PYTHON ?= python
STREAMLIT ?= streamlit
PYTEST ?= pytest

.PHONY: help install install-semantic dev run cli lint format format-check typecheck security sql-lint dwh-check test test-e2e coverage build lock clean

help:
	@echo "Available targets:"
	@echo "  install           Install pinned core runtime dependencies"
	@echo "  install-semantic  Install optional sentence-transformers backend"
	@echo "  dev               Install core + dev dependencies and editable package"
	@echo "  run               Launch the Streamlit web application"
	@echo "  cli               Run sample batch screening via CLI"
	@echo "  lint              Run Ruff linter"
	@echo "  format            Format code with Ruff"
	@echo "  format-check      Verify code formatting"
	@echo "  typecheck         Run mypy strict type checks"
	@echo "  security          Run Bandit SAST and pip-audit"
	@echo "  sql-lint          Run SQLFluff lint on sql/"
	@echo "  dwh-check         Run SQLite warehouse ETL and data-quality checks"
	@echo "  test              Run unit, integration, and e2e tests"
	@echo "  test-e2e          Run Streamlit AppTest end-to-end tests"
	@echo "  coverage          Run tests with branch coverage threshold (>=85%)"
	@echo "  build             Build sdist and wheel"
	@echo "  clean             Remove caches, build artifacts, and temp reports"

install:
	$(PYTHON) -m pip install --upgrade pip setuptools wheel
	$(PYTHON) -m pip install -r requirements.txt
	$(PYTHON) -m pip install --no-deps --no-build-isolation -e .

install-semantic:
	$(PYTHON) -m pip install -r requirements-semantic.txt

dev:
	$(PYTHON) -m pip install --upgrade pip setuptools wheel
	$(PYTHON) -m pip install -r requirements.txt -r requirements-dev.txt
	$(PYTHON) -m pip install --no-deps --no-build-isolation -e .

run:
	$(STREAMLIT) run app.py

cli:
	$(PYTHON) -m resume_screener.cli screen --jd sample_data/job_descriptions/senior_nlp_engineer.txt --resumes sample_data/resumes --engine auto

lint:
	$(PYTHON) -m ruff check src tests scripts app.py

format:
	$(PYTHON) -m ruff format src tests scripts app.py

format-check:
	$(PYTHON) -m ruff format --check src tests scripts app.py

typecheck:
	$(PYTHON) -m mypy src

security:
	$(PYTHON) -m bandit -c pyproject.toml -r src app.py scripts
	$(PYTHON) -m pip_audit -r requirements.txt

sql-lint:
	$(PYTHON) -m sqlfluff lint sql

dwh-check:
	$(PYTHON) scripts/run_dwh_checks.py

test:
	$(PYTEST)

test-e2e:
	$(PYTEST) -m e2e

coverage:
	$(PYTEST) --cov=resume_screener --cov-report=term-missing --cov-report=xml --cov-fail-under=85

build:
	$(PYTHON) -m build

clean:
	rm -rf build dist *.egg-info .pytest_cache .mypy_cache .ruff_cache htmlcov .coverage coverage.xml
