"""Unit tests for TF-IDF, BM25Okapi, and semantic similarity engines."""

from __future__ import annotations

import numpy as np
import pytest

from resume_screener.exceptions import ScoringEngineError
from resume_screener.nlp.embeddings import SentenceTransformerBackend
from resume_screener.nlp.similarity import (
    compute_bm25_scores,
    compute_semantic_scores,
    compute_similarity_metrics,
    compute_tfidf_scores,
)
from tests.conftest import FakeEmbeddingBackend


@pytest.mark.unit
def test_tfidf_and_bm25_rank_relevant_resume_higher() -> None:
    jd = "Looking for Python NLP engineer with PyTorch, embeddings, and semantic search."
    docs = [
        "Senior NLP engineer experienced in Python, PyTorch, embeddings, and semantic search.",
        "Pastry chef specializing in sourdough bread, cake decoration, and catering.",
    ]
    tfidf = compute_tfidf_scores(jd, docs)
    bm25 = compute_bm25_scores(jd, docs)

    assert len(tfidf) == 2
    assert len(bm25) == 2
    assert tfidf[0] > tfidf[1]
    assert bm25[0] > bm25[1]
    assert all(0.0 <= s <= 100.0 for s in (*tfidf, *bm25))


@pytest.mark.unit
def test_similarity_handles_empty_and_homogeneous_inputs() -> None:
    assert compute_tfidf_scores("python", []) == ()
    assert compute_bm25_scores("python", []) == ()
    assert compute_tfidf_scores("   ", ["   "]) == (0.0,)
    assert compute_bm25_scores("the and of", ["python sql"]) == (0.0,)

    # Identical single document should stay positive and bounded in [0, 100].
    single_bm25 = compute_bm25_scores("python sql fastapi", ["python sql fastapi"])
    assert single_bm25[0] > 90.0


@pytest.mark.unit
def test_semantic_scores_with_stub_backend(fake_embedder: FakeEmbeddingBackend) -> None:
    jd = "python nlp nlp sql"
    docs = ["python nlp nlp sql", "react aws"]
    scores = compute_semantic_scores(jd, docs, fake_embedder)
    assert scores[0] > scores[1]
    assert 99.0 <= scores[0] <= 100.0

    metrics = compute_similarity_metrics(jd, docs, embedding_backend=fake_embedder)
    assert metrics.semantic_scores is not None
    assert len(metrics.lexical_scores) == 2


@pytest.mark.unit
def test_semantic_scores_validates_backend_shape() -> None:
    class BadBackend:
        @property
        def model_name(self) -> str:
            return "bad"

        def encode(self, texts: object) -> np.ndarray:
            return np.zeros((1, 4), dtype=np.float32)

    with pytest.raises(ValueError, match="unexpected matrix shape"):
        compute_semantic_scores("python", ["a", "b"], BadBackend())


@pytest.mark.unit
def test_sentence_transformer_backend_handles_empty_batch() -> None:
    backend = SentenceTransformerBackend(model_name="nonexistent/model", local_files_only=True)
    assert backend.model_name == "nonexistent/model"
    assert backend.encode([]).shape == (0, 0)


@pytest.mark.unit
def test_sentence_transformer_backend_error_for_missing_local_model() -> None:
    backend = SentenceTransformerBackend(
        model_name="definitely-does-not-exist/unit-test-model",
        local_files_only=True,
    )
    with pytest.raises(ScoringEngineError):
        backend.encode(["hello world"])
