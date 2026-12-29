"""Optional sentence-transformers embedding backend with clean protocol abstraction."""

from __future__ import annotations

import importlib.util
from collections.abc import Sequence
from typing import Protocol

import numpy as np
from numpy.typing import NDArray

from resume_screener.exceptions import ScoringEngineError

FloatArray = NDArray[np.float32]


class EmbeddingBackend(Protocol):
    """Protocol for dense text embedding encoders (supports dependency injection in tests)."""

    @property
    def model_name(self) -> str:
        """Identifier of the underlying embedding model."""
        ...

    def encode(self, texts: Sequence[str]) -> FloatArray:
        """Encode texts into an L2-normalized 2D float32 array of shape ``(N, D)``."""
        ...


def is_sentence_transformers_available() -> bool:
    """Return True if the optional ``sentence-transformers`` package is installed."""
    return importlib.util.find_spec("sentence_transformers") is not None


class SentenceTransformerBackend:
    """Lazy-loading wrapper around ``sentence_transformers.SentenceTransformer``."""

    def __init__(
        self,
        model_name: str = "sentence-transformers/all-MiniLM-L6-v2",
        local_files_only: bool = False,
    ) -> None:
        self._model_name = model_name
        self._local_files_only = local_files_only
        self._model: object | None = None

    @property
    def model_name(self) -> str:
        """Configured Hugging Face / sentence-transformers model identifier."""
        return self._model_name

    def _load_model(self) -> object:
        if self._model is not None:
            return self._model
        if not is_sentence_transformers_available():
            raise ScoringEngineError(
                "sentence-transformers is not installed. "
                "Install it with: pip install -r requirements-semantic.txt"
            )
        try:
            from sentence_transformers import SentenceTransformer

            self._model = SentenceTransformer(
                self._model_name,
                local_files_only=self._local_files_only,
            )
        except Exception as exc:
            raise ScoringEngineError(
                f"Failed to load embedding model '{self._model_name}': {exc}"
            ) from exc
        return self._model

    def encode(self, texts: Sequence[str]) -> FloatArray:
        """Encode a batch of strings into L2-normalized float32 embeddings."""
        if not texts:
            return np.empty((0, 0), dtype=np.float32)
        model = self._load_model()
        encode_fn = getattr(model, "encode", None)
        if not callable(encode_fn):
            raise ScoringEngineError("Loaded embedding model lacks an encode() method.")
        raw = encode_fn(
            list(texts),
            convert_to_numpy=True,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        return np.asarray(raw, dtype=np.float32)
