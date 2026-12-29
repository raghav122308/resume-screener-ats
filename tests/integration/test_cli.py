"""Integration tests for the resume-screener CLI."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from resume_screener.cli import main
from tests.conftest import SAMPLE_JD_DIR, SAMPLE_RESUMES_DIR


@pytest.mark.integration
def test_cli_screen_table_json_csv_and_dwh_check(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    db_path = tmp_path / "cli_warehouse.db"
    json_out = tmp_path / "out.json"
    dq_out = tmp_path / "dq.json"

    jd_file = SAMPLE_JD_DIR / "senior_nlp_engineer.txt"

    exit_code = main(
        [
            "screen",
            "--jd",
            str(jd_file),
            "--resumes",
            str(SAMPLE_RESUMES_DIR),
            "--engine",
            "lexical",
            "--save-db",
            str(db_path),
        ]
    )
    assert exit_code == 0
    table_stdout = capsys.readouterr().out
    assert "Priya Nair" in table_stdout
    assert db_path.is_file()

    exit_json = main(
        [
            "screen",
            "--jd",
            str(jd_file),
            "--resumes",
            str(SAMPLE_RESUMES_DIR),
            "--engine",
            "lexical",
            "--blind",
            "--format",
            "json",
            "--output",
            str(json_out),
        ]
    )
    assert exit_json == 0
    payload = json.loads(json_out.read_text(encoding="utf-8"))
    assert payload["blind_screening"] is True
    assert payload["candidates"][0]["display_label"] == "Candidate #01"

    exit_csv = main(
        [
            "screen",
            "--jd",
            str(jd_file),
            "--resumes",
            str(SAMPLE_RESUMES_DIR),
            "--engine",
            "lexical",
            "--format",
            "csv",
        ]
    )
    assert exit_csv == 0
    assert "overall_score" in capsys.readouterr().out

    exit_dq = main(["dwh-check", "--db", str(db_path), "--json-output", str(dq_out)])
    assert exit_dq == 0
    assert "PASS" in capsys.readouterr().out
    assert dq_out.is_file()


@pytest.mark.integration
def test_cli_error_codes_for_missing_paths(tmp_path: Path) -> None:
    assert (
        main(["screen", "--jd", str(tmp_path / "no.txt"), "--resumes", str(SAMPLE_RESUMES_DIR)])
        == 2
    )
    assert (
        main(
            [
                "screen",
                "--jd",
                str(SAMPLE_JD_DIR / "senior_nlp_engineer.txt"),
                "--resumes",
                str(tmp_path / "no_dir"),
            ]
        )
        == 2
    )
    assert main(["dwh-check", "--db", str(tmp_path / "missing.db")]) == 2
