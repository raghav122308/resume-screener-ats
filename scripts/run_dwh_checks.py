"""Bootstrap a temporary SQLite warehouse, run idempotent ETL, and verify SQL DQ checks."""

from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = REPO_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from resume_screener.etl import (  # noqa: E402
    format_quality_report_markdown,
    load_screening_result,
    run_data_quality_checks,
)
from resume_screener.matching import screen_resumes  # noqa: E402
from resume_screener.nlp import parse_job_description  # noqa: E402
from resume_screener.parsers import parse_resume_path  # noqa: E402
from resume_screener.storage import ScreeningRepository  # noqa: E402


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate SQLite DWH schema, ETL, and SQL checks.")
    parser.add_argument(
        "--output",
        type=Path,
        default=None,
        help="Optional path to write the JSON data-quality report.",
    )
    return parser.parse_args()


def main() -> int:
    """Run end-to-end warehouse ETL verification using synthetic sample data."""
    args = _parse_args()
    jd_dir = REPO_ROOT / "sample_data" / "job_descriptions"
    resumes_dir = REPO_ROOT / "sample_data" / "resumes"

    resumes = [
        parse_resume_path(path, allowed_root=resumes_dir)
        for path in sorted(resumes_dir.glob("*.txt"))
    ]

    with tempfile.TemporaryDirectory(prefix="ats_dwh_check_") as tmp_dir:
        db_path = Path(tmp_dir) / "warehouse_check.db"
        repo = ScreeningRepository(db_path)

        total_rows = 0
        for jd_file in sorted(jd_dir.glob("*.txt")):
            job = parse_job_description(jd_file.read_text(encoding="utf-8"))
            result = screen_resumes(job=job, resumes=resumes, engine="lexical")
            loaded = load_screening_result(repo, result)
            # Re-run the exact same load to verify idempotency.
            reloaded = load_screening_result(repo, result)
            if loaded != reloaded:
                print(
                    f"Idempotency check failed for {jd_file.name}: {loaded} != {reloaded}",
                    file=sys.stderr,
                )
                return 1
            total_rows += loaded

        report = run_data_quality_checks(repo)
        print(format_quality_report_markdown(report))
        print(f"\nVerified idempotent ETL load ({total_rows} fact rows across all sample roles).")

        # Verify analytical views return expected populated rows.
        rankings = repo.fetch_latest_rankings(limit=50)
        gaps = repo.fetch_top_skill_gaps(limit=10)
        if not rankings or not gaps:
            print("Analytical views returned empty datasets.", file=sys.stderr)
            return 1

        if args.output is not None:
            args.output.parent.mkdir(parents=True, exist_ok=True)
            args.output.write_text(report.model_dump_json(indent=2), encoding="utf-8")

        return 0 if report.all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
