"""Interactive 4-tab Streamlit application for Resume Screener & ATS Matcher."""

from __future__ import annotations

from pathlib import Path
from typing import cast

import pandas as pd
import streamlit as st

from resume_screener.config import DEFAULT_REPO_ROOT, get_settings
from resume_screener.etl import (
    load_screening_result,
    result_to_csv,
    result_to_json,
    result_to_records,
    run_data_quality_checks,
)
from resume_screener.exceptions import ResumeScreenerError, ScoringEngineError
from resume_screener.matching import screen_resumes
from resume_screener.models import (
    EngineRequested,
    ParsedResume,
    ScreeningResult,
    ScoringWeights,
)
from resume_screener.nlp import (
    SentenceTransformerBackend,
    is_sentence_transformers_available,
    parse_job_description,
)
from resume_screener.parsers import extract_raw_text, parse_resume_bytes
from resume_screener.storage import ScreeningRepository
from resume_screener.ui.charts import (
    build_category_coverage_chart,
    build_score_breakdown_chart,
    build_skill_gap_heatmap,
)
from resume_screener.ui.components import (
    inject_theme_css,
    render_hero,
    render_note_card,
    render_skill_pills,
)

SAMPLE_JD_DIR = DEFAULT_REPO_ROOT / "sample_data" / "job_descriptions"
SAMPLE_RESUMES_DIR = DEFAULT_REPO_ROOT / "sample_data" / "resumes"


@st.cache_data(show_spinner=False)
def _load_sample_jds() -> dict[str, str]:
    if not SAMPLE_JD_DIR.is_dir():
        return {}
    jds: dict[str, str] = {}
    for path in sorted(SAMPLE_JD_DIR.glob("*.txt")):
        label = path.stem.replace("_", " ").title()
        jds[label] = path.read_text(encoding="utf-8")
    return jds


@st.cache_data(show_spinner=False)
def _load_sample_resumes() -> tuple[ParsedResume, ...]:
    if not SAMPLE_RESUMES_DIR.is_dir():
        return ()
    resumes: list[ParsedResume] = []
    for path in sorted(SAMPLE_RESUMES_DIR.glob("*.txt")):
        resumes.append(parse_resume_bytes(path.name, path.read_bytes()))
    return tuple(resumes)


@st.cache_resource(show_spinner=False)
def _get_cached_embedding_backend(
    model_name: str,
    local_files_only: bool,
) -> SentenceTransformerBackend:
    return SentenceTransformerBackend(
        model_name=model_name,
        local_files_only=local_files_only,
    )


def _split_csv_skills(raw: str) -> list[str]:
    return [item.strip() for item in raw.split(",") if item.strip()]


def _render_leaderboard_tab(result: ScreeningResult) -> None:
    scores = [m.scores.overall_score for m in result.matches]
    shortlisted_count = sum(1 for m in result.matches if m.is_shortlisted)
    avg_score = sum(scores) / len(scores) if scores else 0.0
    top_score = max(scores) if scores else 0.0

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Candidates Screened", len(result.matches))
    c2.metric("Average Match", f"{avg_score:.1f}%")
    c3.metric("Top Match", f"{top_score:.1f}%")
    c4.metric(
        f"Shortlisted (≥{result.shortlist_threshold:.0f}%)",
        f"{shortlisted_count}/{len(result.matches)}",
    )

    if result.fallback_reason:
        st.info(result.fallback_reason)
    if result.skipped_files:
        skipped_msg = "; ".join(f"{name} ({reason})" for name, reason in result.skipped_files)
        st.warning(f"Skipped {len(result.skipped_files)} file(s): {skipped_msg}")

    st.subheader("Ranked Candidate Leaderboard")
    records = result_to_records(result)
    df = pd.DataFrame(records)
    display_cols = [
        "rank",
        "candidate",
        "match_band",
        "shortlisted",
        "overall_score",
        "similarity_score",
        "required_skill_score",
        "experience_years",
        "education",
        "missing_required_skills",
    ]
    st.dataframe(
        df[display_cols],
        width="stretch",
        hide_index=True,
        column_config={
            "rank": st.column_config.NumberColumn("Rank", width="small"),
            "candidate": "Candidate",
            "match_band": "Band",
            "shortlisted": "Shortlist",
            "overall_score": st.column_config.ProgressColumn(
                "Overall", min_value=0.0, max_value=100.0, format="%.1f"
            ),
            "similarity_score": st.column_config.NumberColumn("Similarity", format="%.1f"),
            "required_skill_score": st.column_config.NumberColumn("Req Skills %", format="%.1f"),
            "experience_years": st.column_config.NumberColumn("Exp (yrs)", format="%.1f"),
            "education": "Education",
            "missing_required_skills": "Missing Required Skills",
        },
    )

    st.subheader("Weighted Score Breakdown")
    st.altair_chart(build_score_breakdown_chart(result), width="stretch")

    dl1, dl2, _ = st.columns([1, 1, 2])
    dl1.download_button(
        label="Download CSV (formula-safe)",
        data=result_to_csv(result),
        file_name=f"ats_rankings_{result.run_id}.csv",
        mime="text/csv",
    )
    dl2.download_button(
        label="Download JSON Report",
        data=result_to_json(result),
        file_name=f"ats_rankings_{result.run_id}.json",
        mime="application/json",
    )


def _render_candidate_tab(result: ScreeningResult) -> None:
    options = {
        f"#{m.rank} — {m.display_label} ({m.scores.overall_score:.1f}%)": m for m in result.matches
    }
    selected_key = st.selectbox("Select Candidate", list(options.keys()))
    match = options[selected_key]

    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Overall Score", f"{match.scores.overall_score:.1f}")
    m2.metric("Similarity", f"{match.scores.similarity_score:.1f}")
    m3.metric("Required Skills", f"{match.scores.required_skill_score:.1f}%")
    m4.metric("Experience", f"{match.resume.experience_years:.1f} yrs")
    m5.metric("Education", match.resume.education_level.value)

    st.caption(
        f"Engine: `{result.engine_used}` · TF-IDF: `{match.scores.tfidf_score:.1f}` · "
        f"BM25: `{match.scores.bm25_score:.1f}`"
        + (
            f" · Semantic: `{match.scores.semantic_score:.1f}`"
            if match.scores.semantic_score is not None
            else ""
        )
    )

    left, right = st.columns(2)
    with left:
        st.markdown("#### Matched Required Skills")
        render_skill_pills(match.gaps.matched_required_skills, variant="ok")
        st.markdown("#### Matched Preferred Skills")
        render_skill_pills(match.gaps.matched_preferred_skills, variant="pref")
        st.markdown("#### Bonus Candidate Skills")
        render_skill_pills(match.gaps.bonus_candidate_skills, variant="bonus")

    with right:
        st.markdown("#### Missing Required Skills (Gaps)")
        render_skill_pills(
            match.gaps.missing_required_skills,
            variant="miss",
            empty_text="No required skill gaps detected!",
        )
        st.markdown("#### Missing Preferred Skills")
        render_skill_pills(
            match.gaps.missing_preferred_skills,
            variant="warn",
            empty_text="No preferred skill gaps detected!",
        )

    if match.gaps.category_coverage:
        st.markdown("#### Category Coverage")
        st.altair_chart(build_category_coverage_chart(match), width="stretch")

    st.markdown("#### Actionable Recommendations")
    for note in match.gaps.recommendations:
        render_note_card(note)

    with st.expander("Resume Preview (respects Blind Screening toggle)"):
        preview = match.resume.redacted_text if match.is_redacted else match.resume.raw_text
        st.text_area("Extracted Text", value=preview, height=240, disabled=True)


def _render_heatmap_tab(result: ScreeningResult) -> None:
    if not result.job.required_skills and not result.job.preferred_skills:
        st.info("No structured taxonomy skills detected in the job description.")
        return

    st.subheader("Cohort Skill-Gap Matrix")
    st.altair_chart(build_skill_gap_heatmap(result), width="stretch")

    st.subheader("Most Frequent Skill Gaps")
    rows: list[dict[str, object]] = []
    total_candidates = len(result.matches)
    for tier, skills in (
        ("Required", result.job.required_skills),
        ("Preferred", result.job.preferred_skills),
    ):
        for skill in skills:
            missing_count = sum(
                1
                for m in result.matches
                if (
                    skill in m.gaps.missing_required_skills
                    if tier == "Required"
                    else skill in m.gaps.missing_preferred_skills
                )
            )
            rows.append(
                {
                    "Skill": skill,
                    "Tier": tier,
                    "Category": result.job.skill_categories.get(skill, "Other"),
                    "Missing": missing_count,
                    "Evaluated": total_candidates,
                    "Gap Rate %": round((missing_count / max(total_candidates, 1)) * 100.0, 1),
                }
            )
    gap_df = pd.DataFrame(rows).sort_values(
        by=["Tier", "Gap Rate %", "Skill"],
        ascending=[False, False, True],
    )
    st.dataframe(gap_df, width="stretch", hide_index=True)


def _render_history_tab(db_path: Path) -> None:
    st.subheader("SQLite Audit Warehouse & Data Quality")
    repo = ScreeningRepository(db_path)
    if not db_path.is_file():
        st.info(
            "No screening runs saved yet. Enable **Save run to SQLite audit warehouse** "
            "in the sidebar to track historical runs and inspect SQL data-quality checks."
        )
        return

    runs = repo.fetch_recent_runs(limit=25)
    if runs:
        st.markdown("#### Recent Screening Runs")
        st.dataframe(pd.DataFrame(runs), width="stretch", hide_index=True)

    gaps = repo.fetch_top_skill_gaps(limit=15)
    if gaps:
        st.markdown("#### Cross-Run Top Required Skill Gaps")
        st.dataframe(pd.DataFrame(gaps), width="stretch", hide_index=True)

    st.markdown("#### Automated SQL Data-Quality Checks")
    report = run_data_quality_checks(repo)
    status_label = "ALL CHECKS PASSED" if report.all_passed else "VALIDATION ISSUES FOUND"
    if report.all_passed:
        st.success(f"{status_label} ({len(report.checks)}/{len(report.checks)})")
    else:
        st.error(status_label)

    dq_rows = [
        {
            "Check": c.check_name,
            "Violations": c.violation_count,
            "Status": "PASS" if c.passed else "FAIL",
        }
        for c in report.checks
    ]
    st.dataframe(pd.DataFrame(dq_rows), width="stretch", hide_index=True)


def render_app() -> None:
    """Configure page and render the full interactive Resume Screener & ATS Matcher app."""
    settings = get_settings()
    st.set_page_config(
        page_title="Resume Screener & ATS Matcher",
        page_icon="📄",
        layout="wide",
        initial_sidebar_state="expanded",
    )
    inject_theme_css()
    render_hero(
        "Resume Screener & ATS Matcher",
        "Parse resumes, compare semantic & lexical similarity against a job description, "
        "rank candidates transparently, and pinpoint skill gaps.",
    )

    with st.sidebar:
        st.header("Screening Controls")
        source_mode = st.radio(
            "Input Source",
            options=["Sample Dataset", "Upload Files"],
            index=0,
        )

        st_available = is_sentence_transformers_available()
        engine_labels: dict[str, EngineRequested] = {
            "Lexical (TF-IDF + BM25 — Instant)": "lexical",
            "Auto (Hybrid w/ fallback)": "auto",
            "Hybrid (Semantic + Lexical)": "hybrid",
            "Semantic (Sentence-Transformers)": "semantic",
        }
        selected_engine_label = st.selectbox(
            "Similarity Engine",
            options=list(engine_labels.keys()),
            index=0,
            help=(
                "Lexical runs offline instantaneously. Hybrid/Semantic use sentence-transformers "
                f"({settings.embedding_model})."
            ),
        )
        engine = engine_labels[selected_engine_label]
        if engine in ("hybrid", "semantic") and not st_available:
            st.warning(
                "Install `requirements-semantic.txt` to enable sentence-transformers embeddings."
            )

        blind_screening = st.toggle(
            "Blind Screening (Redact PII)",
            value=settings.blind_screening_default,
            help="Masks names, emails, phones, and profile URLs before ranking and export.",
        )
        shortlist_threshold = st.slider(
            "Shortlist Threshold (%)",
            min_value=0,
            max_value=100,
            value=int(settings.shortlist_threshold),
            step=5,
        )
        save_to_warehouse = st.toggle(
            "Save run to SQLite audit warehouse",
            value=False,
            help=f"Persists hashed run metrics and skill gaps to {settings.database_path}.",
        )

        with st.expander("Scoring Weights"):
            w_sim = st.slider("Text Similarity", 0.0, 1.0, float(settings.weight_similarity), 0.05)
            w_req = st.slider(
                "Required Skills", 0.0, 1.0, float(settings.weight_required_skills), 0.05
            )
            w_pref = st.slider(
                "Preferred Skills", 0.0, 1.0, float(settings.weight_preferred_skills), 0.05
            )
            w_exp = st.slider("Experience Fit", 0.0, 1.0, float(settings.weight_experience), 0.05)
            w_edu = st.slider("Education Fit", 0.0, 1.0, float(settings.weight_education), 0.05)

        with st.expander("Custom Skill Overrides"):
            extra_req_raw = st.text_input("Add Required Skills (comma-separated)", value="")
            extra_pref_raw = st.text_input("Add Preferred Skills (comma-separated)", value="")

    jd_text = ""
    resumes: list[ParsedResume] = []
    skipped_files: list[tuple[str, str]] = []

    if source_mode == "Sample Dataset":
        sample_jds = _load_sample_jds()
        if not sample_jds:
            st.error("Sample dataset directory not found.")
            return
        selected_jd = st.selectbox("Choose Sample Job Description", list(sample_jds.keys()))
        jd_text = st.text_area(
            "Job Description (editable)",
            value=sample_jds[selected_jd],
            height=190,
        )
        resumes = list(_load_sample_resumes())
    else:
        col_jd, col_res = st.columns(2)
        with col_jd:
            jd_upload = st.file_uploader(
                "Upload Job Description (.txt, .md, .pdf, .docx)",
                type=["txt", "md", "pdf", "docx"],
            )
            jd_text = st.text_area(
                "Or paste Job Description text",
                value="",
                height=160,
                placeholder="Paste job title, required skills, and preferred qualifications...",
            )
            if jd_upload is not None:
                try:
                    _, _, extracted_jd, _ = extract_raw_text(
                        jd_upload.name, jd_upload.getvalue(), settings
                    )
                    jd_text = extracted_jd
                except ResumeScreenerError as exc:
                    st.error(f"Could not parse job description: {exc}")
        with col_res:
            uploads = st.file_uploader(
                f"Upload Candidate Resumes (max {settings.max_resumes_per_run} files, "
                f"{settings.max_file_size_mb} MB each)",
                type=["pdf", "docx", "txt", "md"],
                accept_multiple_files=True,
            )
            if uploads:
                for uploaded in uploads[: settings.max_resumes_per_run]:
                    try:
                        resumes.append(
                            parse_resume_bytes(uploaded.name, uploaded.getvalue(), settings)
                        )
                    except ResumeScreenerError as exc:
                        skipped_files.append((uploaded.name, str(exc)))
                for extra in uploads[settings.max_resumes_per_run :]:
                    skipped_files.append((extra.name, "Exceeded maximum files per run."))

    if not jd_text.strip() or not resumes:
        st.info("Provide a job description and at least one valid resume to view rankings.")
        _render_history_tab(settings.database_path)
        return

    try:
        weights = ScoringWeights(
            similarity=w_sim,
            required_skills=w_req,
            preferred_skills=w_pref,
            experience=w_exp,
            education=w_edu,
        )
    except ValueError as exc:
        st.error(str(exc))
        return

    job = parse_job_description(
        jd_text,
        extra_required_skills=_split_csv_skills(extra_req_raw),
        extra_preferred_skills=_split_csv_skills(extra_pref_raw),
    )

    backend = None
    if engine in ("hybrid", "semantic") and st_available:
        backend = _get_cached_embedding_backend(
            settings.embedding_model, settings.embedding_local_only
        )

    try:
        with st.spinner("Scoring resumes and analyzing skill gaps..."):
            result = screen_resumes(
                job=job,
                resumes=resumes,
                engine=cast(EngineRequested, engine),
                weights=weights,
                shortlist_threshold=float(shortlist_threshold),
                blind_screening=blind_screening,
                embedding_backend=backend,
                skipped_files=skipped_files,
                settings=settings,
            )
    except ScoringEngineError as exc:
        st.error(str(exc))
        return

    if save_to_warehouse:
        save_sig = (
            result.job.content_hash,
            tuple(m.resume.content_hash for m in result.matches),
            result.engine_used,
            result.blind_screening,
            result.shortlist_threshold,
            result.weights.model_dump_json(),
        )
        if st.session_state.get("_last_saved_sig") != save_sig:
            repo = ScreeningRepository(settings.database_path)
            load_screening_result(repo, result)
            st.session_state["_last_saved_sig"] = save_sig

    tab_rank, tab_detail, tab_matrix, tab_history = st.tabs(
        [
            "Screen & Rank",
            "Candidate Deep Dive",
            "Skill Gap Matrix",
            "History & Data Quality",
        ]
    )
    with tab_rank:
        _render_leaderboard_tab(result)
    with tab_detail:
        _render_candidate_tab(result)
    with tab_matrix:
        _render_heatmap_tab(result)
    with tab_history:
        _render_history_tab(settings.database_path)
