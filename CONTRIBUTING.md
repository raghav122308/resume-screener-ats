# Contributing to Resume Screener & ATS Matcher

Thank you for your interest in contributing! Every improvement — from bug fixes
and parser hardening to new NLP metrics, skills taxonomy entries, and docs — is
welcome.

## Prerequisites

- Python **3.11+** (3.11–3.14 supported)
- Git
- Optional: Docker, or `sentence-transformers` extras for dense semantic embeddings

## Local Development Setup

```bash
git clone https://github.com/raghav122308/resume-screener-ats.git
cd resume-screener-ats
python -m venv .venv
# Linux / macOS:
source .venv/bin/activate
# Windows PowerShell:
# .\.venv\Scripts\Activate.ps1

pip install -r requirements.txt -r requirements-dev.txt
pip install --no-build-isolation -e .
```

Optional semantic embedding backend:

```bash
pip install -r requirements-semantic.txt
```

See [docs/local-setup.md](docs/local-setup.md) for full Windows and POSIX instructions.

## Workflow & Conventions

1. Fork the repository and create a feature branch from `main`:
   - `feat/<short-name>` for features
   - `fix/<short-name>` for bug fixes
   - `docs/<short-name>` for documentation
   - `chore/<short-name>` for maintenance or CI updates
2. Keep pull requests focused and small.
3. Follow [Conventional Commits](https://www.conventionalcommits.org/) for commit messages
   (e.g., `feat(nlp): add alias matching for cloud skills`).
4. Never commit real resumes, personal contact details, API keys, `.env` files, or
   local SQLite databases. Use synthetic fixtures with `@example.com` emails only.

## Quality Checks Before Opening a PR

Run the full check suite locally (CI enforces all of these):

```bash
# POSIX
make lint
make format-check
make typecheck
make security
make sql-lint
make dwh-check
make coverage

# Windows PowerShell
.\scripts\dev.ps1 all
```

## Pull Request Checklist

- [ ] Code follows the `src/resume_screener/` modular layout with type hints and docstrings
- [ ] Unit, integration, or e2e tests added/updated for behavioral changes
- [ ] Coverage remains at or above 85%
- [ ] SQL schema/checks validated when touching `sql/` or `etl/`
- [ ] Documentation updated if CLI flags, config vars, or UI flows changed
- [ ] No real candidate data, secrets, or internal URLs added
