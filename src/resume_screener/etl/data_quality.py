"""Automated SQL data-quality check runner for the SQLite audit warehouse."""

from __future__ import annotations

from pathlib import Path

from resume_screener.config import DEFAULT_REPO_ROOT
from resume_screener.exceptions import DataQualityError
from resume_screener.models import DataQualityCheckResult, DataQualityReport
from resume_screener.storage.repository import ScreeningRepository

DEFAULT_CHECKS_PATH = DEFAULT_REPO_ROOT / "sql" / "validation_checks.sql"


def _split_sql_statements(sql_text: str) -> list[str]:
    """Split a SQL script into individual non-empty statements terminated by semicolons."""
    statements: list[str] = []
    current: list[str] = []
    for line in sql_text.splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("--"):
            continue
        current.append(line)
        if stripped.endswith(";"):
            statements.append("\n".join(current))
            current = []
    if current:
        trailing = "\n".join(current).strip()
        if trailing:
            statements.append(trailing)
    return statements


def run_data_quality_checks(
    repository: ScreeningRepository,
    checks_path: Path = DEFAULT_CHECKS_PATH,
    *,
    raise_on_failure: bool = False,
) -> DataQualityReport:
    """Execute every validation query in ``validation_checks.sql`` and return a report."""
    if not checks_path.is_file():
        raise DataQualityError(f"Validation SQL file not found: {checks_path}")

    statements = _split_sql_statements(checks_path.read_text(encoding="utf-8"))
    if not statements:
        raise DataQualityError("No validation SQL statements found.")

    results: list[DataQualityCheckResult] = []
    with repository.connect() as conn:
        for statement in statements:
            row = conn.execute(statement).fetchone()
            if row is None:
                raise DataQualityError("Validation check query returned no rows.")
            check_name = str(row["check_name"])
            violations = int(row["violation_count"])
            results.append(
                DataQualityCheckResult(
                    check_name=check_name,
                    violation_count=violations,
                    passed=(violations == 0),
                )
            )

    row_counts = repository.fetch_table_counts()
    report = DataQualityReport(
        database_path=str(repository.database_path),
        checks=tuple(results),
        row_counts=row_counts,
    )
    if raise_on_failure and not report.all_passed:
        failed = ", ".join(c.check_name for c in report.checks if not c.passed)
        raise DataQualityError(f"Data-quality checks failed: {failed}")
    return report


def format_quality_report_markdown(report: DataQualityReport) -> str:
    """Format a ``DataQualityReport`` as a concise Markdown summary table."""
    lines = [
        f"### Data-Quality Report (`{report.database_path}`)",
        "",
        "| Check | Violations | Status |",
        "| --- | ---: | --- |",
    ]
    for check in report.checks:
        status = "PASS" if check.passed else "FAIL"
        lines.append(f"| `{check.check_name}` | {check.violation_count} | {status} |")
    overall = "PASS" if report.all_passed else "FAIL"
    lines.extend(["", f"**Overall:** {overall}"])
    return "\n".join(lines)
