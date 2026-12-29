"""High-level orchestration engine for parsing, similarity scoring, ranking, and gap analysis."""

from __future__ import annotations

from collections.abc import Sequence

from resume_screener.config import AppSettings, get_settings
from resume_screener.exceptions import ScoringEngineError
from resume_screener.matching.gap_analyzer import analyze_skill_gaps
from resume_screener.matching.scorer import compute_score_breakdown, get_match_band
from resume_screener.models import (
    CandidateMatch,
    EngineRequested,
    EngineUsed,
    JobDescription,
    ParsedResume,
    ScreeningResult,
    ScoringWeights,
)
from resume_screener.nlp.embeddings import (
    EmbeddingBackend,
    SentenceTransformerBackend,
    is_sentence_transformers_available,
)
from resume_screener.nlp.similarity import compute_similarity_metrics


def _resolve_engine(
    requested: EngineRequested,
    settings: AppSettings,
    embedding_backend: EmbeddingBackend | None,
) -> tuple[EngineUsed, EmbeddingBackend | None, str | None]:
    """Select active scoring engine and handle graceful fallback in ``auto`` mode."""
    if requested == "lexical":
        return "lexical", None, None

    if embedding_backend is not None:
        engine_used: EngineUsed = "semantic" if requested == "semantic" else "hybrid"
        return engine_used, embedding_backend, None

    if not is_sentence_transformers_available():
        msg = (
            "Optional package 'sentence-transformers' is not installed; "
            "falling back to lexical (TF-IDF + BM25) engine."
        )
        if requested in ("semantic", "hybrid"):
            raise ScoringEngineError(msg)
        return "lexical", None, msg

    backend = SentenceTransformerBackend(
        model_name=settings.embedding_model,
        local_files_only=settings.embedding_local_only,
    )
    if requested == "auto":
        try:
            # Verify the model can be initialized before committing to hybrid mode.
            backend.encode(["initialization probe"])
        except ScoringEngineError as exc:
            return "lexical", None, f"Semantic backend unavailable ({exc}); using lexical engine."
        return "hybrid", backend, None

    return requested, backend, None


def screen_resumes(
    job: JobDescription,
    resumes: Sequence[ParsedResume],
    *,
    engine: EngineRequested = "auto",
    weights: ScoringWeights | None = None,
    shortlist_threshold: float | None = None,
    blind_screening: bool = False,
    embedding_backend: EmbeddingBackend | None = None,
    skipped_files: Sequence[tuple[str, str]] = (),
    settings: AppSettings | None = None,
) -> ScreeningResult:
    """Match, score, rank candidates, and generate skill-gap diagnostics.

    Args:
        job: Parsed job description target.
        resumes: Validated and parsed candidate resumes.
        engine: Similarity engine mode (``auto``, ``hybrid``, ``semantic``, or ``lexical``).
        weights: Optional custom scoring weights (auto-normalized).
        shortlist_threshold: Minimum overall score (0-100) to mark candidate shortlisted.
        blind_screening: When True, redact names/PII from labels and match texts.
        embedding_backend: Optional injected encoder (used for caching or deterministic tests).
        skipped_files: Files skipped during ingestion as ``(filename, reason)`` pairs.
        settings: Optional application settings override.

    Returns:
        Structured ``ScreeningResult`` sorted from highest to lowest overall score.
    """
    cfg = settings or get_settings()
    active_weights = (
        weights
        if weights is not None
        else ScoringWeights(
            similarity=cfg.weight_similarity,
            required_skills=cfg.weight_required_skills,
            preferred_skills=cfg.weight_preferred_skills,
            experience=cfg.weight_experience,
            education=cfg.weight_education,
        )
    ).normalized()
    threshold = cfg.shortlist_threshold if shortlist_threshold is None else shortlist_threshold

    engine_used, active_backend, fallback_reason = _resolve_engine(
        requested=engine,
        settings=cfg,
        embedding_backend=embedding_backend,
    )

    if not resumes:
        return ScreeningResult(
            job=job,
            engine_requested=engine,
            engine_used=engine_used,
            embedding_model=active_backend.model_name if active_backend else None,
            fallback_reason=fallback_reason,
            weights=active_weights,
            shortlist_threshold=threshold,
            blind_screening=blind_screening,
            matches=(),
            skipped_files=tuple(skipped_files),
        )

    resume_texts = [
        resume.redacted_text if blind_screening else resume.raw_text
        for resume in resumes
    ]
    if active_backend is not None:
        try:
            sim = compute_similarity_metrics(
                jd_text=job.raw_text,
                resume_texts=resume_texts,
                embedding_backend=active_backend,
            )
        except ScoringEngineError as exc:
            if engine != "auto":
                raise
            engine_used = "lexical"
            active_backend = None
            fallback_reason = f"Semantic scoring failed ({exc}); using lexical engine."
            sim = compute_similarity_metrics(
                jd_text=job.raw_text,
                resume_texts=resume_texts,
                embedding_backend=None,
            )
    else:
        sim = compute_similarity_metrics(
            jd_text=job.raw_text,
            resume_texts=resume_texts,
            embedding_backend=None,
        )

    temp_matches: list[CandidateMatch] = []
    for idx, resume in enumerate(resumes):
        gaps = analyze_skill_gaps(resume, job)
        scores = compute_score_breakdown(
            engine_used=engine_used,
            tfidf_score=sim.tfidf_scores[idx],
            bm25_score=sim.bm25_scores[idx],
            lexical_score=sim.lexical_scores[idx],
            semantic_score=sim.semantic_scores[idx] if sim.semantic_scores is not None else None,
            matched_required=len(gaps.matched_required_skills),
            total_required=len(job.required_skills),
            matched_preferred=len(gaps.matched_preferred_skills),
            total_preferred=len(job.preferred_skills),
            candidate_experience=resume.experience_years,
            required_experience=job.min_experience_years,
            candidate_education=resume.education_level,
            required_education=job.required_education,
            weights=active_weights,
        )
        temp_matches.append(
            CandidateMatch(
                rank=idx + 1,
                resume=resume,
                display_label=resume.display_name,
                is_redacted=blind_screening,
                is_shortlisted=scores.overall_score >= threshold,
                match_band=get_match_band(scores.overall_score),
                scores=scores,
                gaps=gaps,
            )
        )

    # Deterministic tie-breaking: overall score desc, required skill score desc, candidate_id asc.
    ordered = sorted(
        temp_matches,
        key=lambda m: (
            -m.scores.overall_score,
            -m.scores.required_skill_score,
            m.resume.candidate_id,
        ),
    )

    ranked = tuple(
        match.model_copy(
            update={
                "rank": position,
                "display_label": (
                    f"Candidate #{position:02d}" if blind_screening else match.resume.display_name
                ),
            }
        )
        for position, match in enumerate(ordered, start=1)
    )

    return ScreeningResult(
        job=job,
        engine_requested=engine,
        engine_used=engine_used,
        embedding_model=active_backend.model_name if active_backend else None,
        fallback_reason=fallback_reason,
        weights=active_weights,
        shortlist_threshold=threshold,
        blind_screening=blind_screening,
        matches=ranked,
        skipped_files=tuple(skipped_files),
    )
