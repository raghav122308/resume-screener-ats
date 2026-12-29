## Summary

<!-- Briefly describe what this PR changes and why. -->

## Type of Change

- [ ] Feature (`feat`)
- [ ] Bug fix (`fix`)
- [ ] Documentation (`docs`)
- [ ] Refactor / Architecture (`refactor`)
- [ ] Tests / QA / DWH checks (`test`)
- [ ] CI / Dependencies / Chore (`chore`)

## Verification

- [ ] `ruff check` and `ruff format --check` pass
- [ ] `mypy src` passes
- [ ] `bandit -r src app.py scripts` passes
- [ ] `sqlfluff lint sql` and `python scripts/run_dwh_checks.py` pass
- [ ] `pytest --cov=resume_screener --cov-fail-under=85` passes (unit, integration, e2e)

## Security & Privacy Checklist

- [ ] No real resumes, PII, credentials, API keys, or internal URLs included
- [ ] Any new file parsing or export paths include validation/escaping tests
- [ ] Documentation updated where needed
