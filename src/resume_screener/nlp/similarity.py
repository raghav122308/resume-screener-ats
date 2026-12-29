"""Lexical (TF-IDF, BM25) and semantic (embedding cosine) similarity engines."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

import numpy as np
from rank_bm25 import BM25Plus
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

from resume_screener.nlp.embeddings import EmbeddingBackend
from resume_screener.nlp.preprocessing import tokenize


@dataclass(frozen=True, slots=True)
class SimilarityMetrics:
    """Pairwise text similarity metrics scaled to ``[0, 100]`` per resume."""

    tfidf_scores: tuple[float, ...]
    bm25_scores: tuple[float, ...]
    lexical_scores: tuple[float, ...]
    semantic_scores: tuple[float, ...] | None


def _clamp_pct(value: float) -> float:
    return round(float(max(0.0, min(100.0, value))), 2)


def compute_tfidf_scores(jd_text: str, resume_texts: Sequence[str]) -> tuple[float, ...]:
    """Compute TF-IDF (1-2 gram, sublinear TF) cosine similarity scaled 0-100."""
    if not resume_texts:
        return ()
    corpus = [jd_text, *resume_texts]
    if not any(doc.strip() for doc in corpus):
        return tuple(0.0 for _ in resume_texts)

    vectorizer = TfidfVectorizer(
        ngram_range=(1, 2),
        sublinear_tf=True,
        stop_words="english",
        min_df=1,
    )
    try:
        matrix = vectorizer.fit_transform(corpus)
    except ValueError:
        return tuple(0.0 for _ in resume_texts)

    similarities = cosine_similarity(matrix[0:1], matrix[1:]).ravel()
    # Map cosine similarity [0, 1] directly to percentage [0, 100].
    return tuple(_clamp_pct(float(score) * 100.0) for score in similarities)


def compute_bm25_scores(jd_text: str, resume_texts: Sequence[str]) -> tuple[float, ...]:
    """Compute BM25Plus relevance scores combined with query-term coverage (0-100)."""
    if not resume_texts:
        return ()

    query_tokens = tokenize(jd_text, remove_stopwords=True)
    if not query_tokens:
        return tuple(0.0 for _ in resume_texts)

    tokenized_docs = [tokenize(text, remove_stopwords=True) or ["_empty_"] for text in resume_texts]
    unique_query = set(query_tokens)

    # BM25Plus preserves positive IDF on small or homogeneous candidate corpora.
    bm25 = BM25Plus([query_tokens, *tokenized_docs])
    raw_all = [float(score) for score in bm25.get_scores(query_tokens)]
    anchor_score = max(raw_all[0], 0.0)
    doc_scores = [max(score, 0.0) for score in raw_all[1:]]
    normalizer = max(anchor_score, max(doc_scores, default=0.0), 1e-9)

    results: list[float] = []
    for doc_tokens, raw in zip(tokenized_docs, doc_scores, strict=True):
        normalized_bm25 = (raw / normalizer) * 100.0
        coverage = (len(unique_query & set(doc_tokens)) / len(unique_query)) * 100.0
        blended = 0.60 * normalized_bm25 + 0.40 * coverage
        results.append(_clamp_pct(blended))
    return tuple(results)


def compute_semantic_scores(
    jd_text: str,
    resume_texts: Sequence[str],
    backend: EmbeddingBackend,
) -> tuple[float, ...]:
    """Compute cosine similarity over dense embeddings scaled 0-100."""
    if not resume_texts:
        return ()
    embeddings = backend.encode([jd_text, *resume_texts])
    if embeddings.shape[0] != len(resume_texts) + 1 or embeddings.shape[1] == 0:
        raise ValueError("Embedding backend returned unexpected matrix shape.")

    norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
    safe_norms = np.where(norms > 0.0, norms, 1.0)
    normalized = embeddings / safe_norms

    jd_vec = normalized[0]
    doc_vecs = normalized[1:]
    raw_cosines = doc_vecs @ jd_vec
    # Clamp negative cosines to 0 before converting to percentage score.
    return tuple(_clamp_pct(max(0.0, float(sim)) * 100.0) for sim in raw_cosines)


def compute_similarity_metrics(
    jd_text: str,
    resume_texts: Sequence[str],
    embedding_backend: EmbeddingBackend | None = None,
) -> SimilarityMetrics:
    """Compute TF-IDF, BM25, blended lexical, and optional semantic similarity scores."""
    tfidf_scores = compute_tfidf_scores(jd_text, resume_texts)
    bm25_scores = compute_bm25_scores(jd_text, resume_texts)
    lexical_scores = tuple(
        _clamp_pct(0.50 * tfidf + 0.50 * bm25)
        for tfidf, bm25 in zip(tfidf_scores, bm25_scores, strict=True)
    )
    semantic_scores = (
        compute_semantic_scores(jd_text, resume_texts, embedding_backend)
        if embedding_backend is not None
        else None
    )
    return SimilarityMetrics(
        tfidf_scores=tfidf_scores,
        bm25_scores=bm25_scores,
        lexical_scores=lexical_scores,
        semantic_scores=semantic_scores,
    )
