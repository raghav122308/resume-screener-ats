"""NLP preprocessing, taxonomy, skill extraction, embeddings, and similarity scoring."""

from __future__ import annotations

from resume_screener.nlp.embeddings import (
    EmbeddingBackend,
    SentenceTransformerBackend,
    is_sentence_transformers_available,
)
from resume_screener.nlp.experience_extractor import (
    extract_education_level,
    extract_experience_years,
    extract_min_experience_years,
)
from resume_screener.nlp.preprocessing import (
    clean_text,
    extract_contact_info,
    extract_top_keywords,
    infer_candidate_name,
    redact_pii,
    tokenize,
)
from resume_screener.nlp.similarity import (
    SimilarityMetrics,
    compute_bm25_scores,
    compute_semantic_scores,
    compute_similarity_metrics,
    compute_tfidf_scores,
)
from resume_screener.nlp.skill_extractor import (
    extract_skills,
    extract_skills_with_categories,
    parse_job_description,
)

__all__ = [
    "EmbeddingBackend",
    "SentenceTransformerBackend",
    "SimilarityMetrics",
    "clean_text",
    "compute_bm25_scores",
    "compute_semantic_scores",
    "compute_similarity_metrics",
    "compute_tfidf_scores",
    "extract_contact_info",
    "extract_education_level",
    "extract_experience_years",
    "extract_min_experience_years",
    "extract_skills",
    "extract_skills_with_categories",
    "extract_top_keywords",
    "infer_candidate_name",
    "is_sentence_transformers_available",
    "parse_job_description",
    "redact_pii",
    "tokenize",
]
