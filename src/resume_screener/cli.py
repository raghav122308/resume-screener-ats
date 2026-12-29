"""Command-line interface for batch resume screening and DWH quality checks."""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from pathlib import Path

from resume_screener.config import get_settings
from resume_screener.etl import (
    format_quality_report_markdown,
    load_screening_result,
    result_to_csv,
    result_to_json,
    run_data_quality_checks,
)
from resume_screener.exceptions import ResumeScreenerError
from resume_screener.matching import screen_resumes
from resume_screener.models import ParsedResume
from resume_screener.nlp import parse_job_description
from resume_screener.parsers import parse_resume_path
from resume_screener.parsers.security import ALLOWED_EXTENSIONS
from resume_screener.storage import ScreeningRepository


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="resume-screener",
        description="NLP-powered Resume Screener, ATS Matcher, and DWH quality CLI.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    screen = sub.add_parser("screen", help="Match and rank resumes against a job description.")
    screen.add_argument("--jd", type=Path, required=True, help="Path to job description file.")
    screen.add_argument(
        "--resumes",
        type=Path,
        required=True,
        help="Directory containing candidate resume files (.pdf, .docx, .txt, .md).",
    )
    screen.add_argument(
        "--engine",
        choices=("auto", "hybrid", "semantic", "lexical"),
        default="auto",
        help="Similarity scoring engine.",
    )
    screen.add_argument(
        "--threshold",
        type=float,
        default=None,
        help="Shortlist score threshold (0-100).",
    )
    screen.add_argument(
        "--blind",
        action="store_true",
        help="Enable blind screening mode (redact names and contact PII).",
    )
    screen.add_argument(
        "--format",
        dest="output_format",
        choices=("table", "json", "csv"),
        default="table",
        help="Output format.",
    )
    screen.add_argument("--output", type=Path, default=None, help="Optional output file path.")
    screen.add_argument(
        "--save-db",
        type=Path,
        default=None,
        help="Persist screening run to specified SQLite audit warehouse path.",
    )

    dq = sub.add_parser("dwh-check", help="Run SQL data-quality checks against SQLite warehouse.")
    dq.add_argument(
        "--db",
        type=Path,
        default=None,
        help="Path to SQLite database (defaults to ATS_DATABASE_PATH).",
    )
    dq.add_argument(
        "--json-output",
        type=Path,
        default=None,
        help="Optional path to save JSON report.",
    )
    return parser


def _format_table(
    rows: list[tuple[int, str, str, float, float, str]],
    engine_used: str,
    job_title: str,
) -> str:
    lines = [
        f"Job: {job_title} | Engine: {engine_used}",
        "",
        f"{'Rank':<5} {'Candidate':<26} {'Match Band':<15} {'Score':>7} {'Req%':>7}"
        "  Missing Skills",
        "-" * 95,
    ]
    for rank, label, band, score, req_pct, missing in rows:
        lines.append(f"{rank:<5} {label:<26} {band:<15} {score:>7.1f} {req_pct:>7.1f}  {missing}")
    return "\n".join(lines)


def _run_screen_command(args: argparse.Namespace) -> int:
    settings = get_settings()
    jd_path: Path = args.jd
    resumes_dir: Path = args.resumes

    if not jd_path.is_file():
        print(f"Error: Job description file not found: {jd_path}", file=sys.stderr)
        return 2
    if not resumes_dir.is_dir():
        print(f"Error: Resumes directory not found: {resumes_dir}", file=sys.stderr)
        return 2

    jd_text = jd_path.read_text(encoding="utf-8")
    job = parse_job_description(jd_text)

    resumes: list[ParsedResume] = []
    skipped: list[tuple[str, str]] = []
    for candidate_file in sorted(resumes_dir.iterdir()):
        if not candidate_file.is_file():
            continue
        if candidate_file.suffix.lower() not in ALLOWED_EXTENSIONS:
            continue
        if len(resumes) >= settings.max_resumes_per_run:
            skipped.append((candidate_file.name, "Exceeded max resumes per run."))
            continue
        try:
            resumes.append(
                parse_resume_path(candidate_file, allowed_root=resumes_dir, settings=settings)
            )
        except ResumeScreenerError as exc:
            skipped.append((candidate_file.name, str(exc)))

    result = screen_resumes(
        job=job,
        resumes=resumes,
        engine=args.engine,
        shortlist_threshold=args.threshold,
        blind_screening=bool(args.blind),
        skipped_files=skipped,
        settings=settings,
    )

    if args.save_db is not None:
        repo = ScreeningRepository(args.save_db)
        loaded = load_screening_result(repo, result)
        print(
            f"Saved run {result.run_id} ({loaded} fact rows) to {args.save_db}",
            file=sys.stderr,
        )

    if args.output_format == "json":
        output_text = result_to_json(result)
    elif args.output_format == "csv":
        output_text = result_to_csv(result)
    else:
        table_rows = [
            (
                match.rank,
                match.display_label[:25],
                match.match_band,
                match.scores.overall_score,
                match.scores.required_skill_score,
                ", ".join(match.gaps.missing_required_skills[:4]) or "None",
            )
            for match in result.matches
        ]
        output_text = _format_table(table_rows, result.engine_used, result.job.title)

    if args.output is not None:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(output_text, encoding="utf-8")
        print(f"Wrote output to {args.output}", file=sys.stderr)
    else:
        print(output_text)

    if result.fallback_reason:
        print(f"Note: {result.fallback_reason}", file=sys.stderr)
    return 0


def _run_dwh_command(args: argparse.Namespace) -> int:
    settings = get_settings()
    db_path: Path = args.db or settings.database_path
    repo = ScreeningRepository(db_path)
    if not db_path.is_file():
        print(f"Error: SQLite database not found: {db_path}", file=sys.stderr)
        return 2
    report = run_data_quality_checks(repo)
    print(format_quality_report_markdown(report))
    if args.json_output is not None:
        args.json_output.parent.mkdir(parents=True, exist_ok=True)
        args.json_output.write_text(report.model_dump_json(indent=2), encoding="utf-8")
    return 0 if report.all_passed else 1


def main(argv: Sequence[str] | None = None) -> int:
    """CLI entrypoint registered as ``resume-screener``."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.command == "screen":
        return _run_screen_command(args)
    if args.command == "dwh-check":
        return _run_dwh_command(args)
    parser.error(f"Unknown command: {args.command}")
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
