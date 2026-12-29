"""End-to-end tests exercising the Streamlit UI via AppTest."""

from __future__ import annotations

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP_PATH = Path(__file__).resolve().parents[2] / "app.py"


@pytest.mark.e2e
def test_streamlit_app_renders_sample_rankings_without_errors() -> None:
    at = AppTest.from_file(str(APP_PATH), default_timeout=30).run()

    assert not at.exception
    assert len(at.metric) >= 4
    metric_labels = [m.label for m in at.metric]
    assert "Candidates Screened" in metric_labels
    assert "Top Match" in metric_labels
    assert len(at.dataframe) >= 1


@pytest.mark.e2e
def test_streamlit_blind_screening_toggle_anonymizes_candidates() -> None:
    at = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
    assert not at.exception

    blind_toggle = next(t for t in at.toggle if "Blind Screening" in t.label)
    blind_toggle.set_value(True).run()

    assert not at.exception
    leaderboard = at.dataframe[0].value
    assert leaderboard.iloc[0]["candidate"] == "Candidate #01"


@pytest.mark.e2e
def test_streamlit_switching_sample_jd_updates_top_candidate() -> None:
    at = AppTest.from_file(str(APP_PATH), default_timeout=30).run()
    assert not at.exception

    jd_select = next(sb for sb in at.selectbox if "Sample Job Description" in sb.label)
    jd_select.select("Data Analytics Engineer").run()

    assert not at.exception
    leaderboard = at.dataframe[0].value
    assert leaderboard.iloc[0]["candidate"] == "Meera Iyer"
