"""Unit tests for CSV formula-injection neutralization and JSON/CSV export."""

from __future__ import annotations

import json

import pytest

from resume_screener.etl.exporters import (
    neutralize_csv_cell,
    result_to_csv,
    result_to_json,
)
from resume_screener.matching import screen_resumes
from resume_screener.nlp import parse_job_description
from resume_screener.parsers import parse_resume_bytes


@pytest.mark.unit
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("=SUM(A1:A2)", "'=SUM(A1:A2)"),
        ("+1+1", "'+1+1"),
        ("-cmd|'/C calc'!A0", "'-cmd|'/C calc'!A0"),
        ("@HYPERLINK('http://evil')", "'@HYPERLINK('http://evil')"),
        ("\tpayload", "'\tpayload"),
        ("\rpayload", "'\rpayload"),
        ("Safe Value", "Safe Value"),
    ],
)
def test_neutralize_csv_cell(raw: str, expected: str) -> None:
    assert neutralize_csv_cell(raw) == expected


@pytest.mark.unit
def test_result_to_csv_and_json_neutralize_and_redact() -> None:
    jd = parse_job_description("Role\nRequired:\n- Python\n")
    resume = parse_resume_bytes("cv.txt", b"=cmd|evil\nPython developer\n")
    result = screen_resumes(job=jd, resumes=[resume], engine="lexical", blind_screening=True)

    csv_text = result_to_csv(result)
    assert "Candidate #01" in csv_text
    assert "redacted_01.txt" in csv_text

    payload = json.loads(result_to_json(result))
    assert payload["blind_screening"] is True
    assert payload["candidates"][0]["display_label"] == "Candidate #01"
    assert "raw_text" not in payload["candidates"][0]

    empty_res = screen_resumes(job=jd, resumes=[], engine="lexical")
    assert result_to_csv(empty_res) == ""
