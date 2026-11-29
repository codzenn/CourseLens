import asyncio
import threading
from collections.abc import Sequence
from math import isfinite
from typing import Any, Protocol

import numpy as np
from pydantic import BaseModel, ConfigDict, Field

from app.retrieval.schemas import RetrievedChunk


class RerankerError(RuntimeError):
    """Raised when cross-encoder loading or scoring fails."""


class Reranker(Protocol):
    async def rerank(
        self,
        query: str,
        candidates: Sequence[RetrievedChunk],
        *,
        top_k: int | None = None,
    ) -> list[RetrievedChunk]:
        """Return candidates ordered by query-conditioned relevance."""
        ...


class CrossEncoderRerankerConfig(BaseModel):
    """Lazy-loaded Sentence Transformers cross-encoder options."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    model_name: str = "cross-encoder/ms-marco-MiniLM-L6-v2"
    device: str = "auto"
    batch_size: int = Field(default=16, ge=1, le=256)


class SentenceTransformersCrossEncoderReranker:
    """Scores query-passage pairs and caches the model after its first load."""

    def __init__(
        self,
        config: CrossEncoderRerankerConfig | None = None,
        model: Any | None = None,
    ) -> None:
        self.config = config or CrossEncoderRerankerConfig()
        self._model = model
        self._load_error: str | None = None
        self._model_lock = threading.Lock()

    @staticmethod
    def _auto_device() -> str:
        import torch

        if torch.cuda.is_available():
            return "cuda"
        if torch.backends.mps.is_available():
            return "mps"
        return "cpu"

    @property
    def model(self) -> Any:
        if self._model is not None:
            return self._model
        if self._load_error is not None:
            raise RerankerError(self._load_error)

        with self._model_lock:
            if self._model is not None:
                return self._model
            if self._load_error is not None:
                raise RerankerError(self._load_error)
            try:
                from sentence_transformers import CrossEncoder

                device = (
                    self._auto_device()
                    if self.config.device == "auto"
                    else self.config.device
                )
                self._model = CrossEncoder(
                    self.config.model_name,
                    device=device,
                )
            except Exception as exc:
                self._load_error = "Unable to load the cross-encoder reranker."
                raise RerankerError(self._load_error) from exc
        return self._model

    async def rerank(
        self,
        query: str,
        candidates: Sequence[RetrievedChunk],
        *,
        top_k: int | None = None,
    ) -> list[RetrievedChunk]:
        if not isinstance(query, str) or not query.strip():
            raise ValueError("A non-empty reranker query is required.")
        if top_k is not None and (
            isinstance(top_k, bool) or not isinstance(top_k, int) or top_k < 1
        ):
            raise ValueError("top_k must be a positive integer when provided.")
        if not candidates:
            return []

        try:
            scores = await asyncio.to_thread(self._score, query.strip(), candidates)
        except RerankerError:
            raise
        except Exception as exc:
            raise RerankerError("Cross-encoder scoring failed.") from exc

        if len(scores) != len(candidates):
            raise RerankerError("Cross-encoder returned an invalid score count.")
        if any(not isfinite(score) for score in scores):
            raise RerankerError("Cross-encoder returned a non-finite score.")

        ranked = [
            chunk.model_copy(update={"reranker_score": float(score)})
            for chunk, score in zip(candidates, scores, strict=True)
        ]
        ranked.sort(
            key=lambda chunk: (
                -(chunk.reranker_score or 0.0),
                str(chunk.chunk_id),
            )
        )
        return ranked if top_k is None else ranked[:top_k]

    def _score(
        self,
        query: str,
        candidates: Sequence[RetrievedChunk],
    ) -> list[float]:
        pairs = [(query, chunk.content) for chunk in candidates]
        raw_scores = self.model.predict(
            pairs,
            batch_size=self.config.batch_size,
            show_progress_bar=False,
            convert_to_numpy=True,
        )
        try:
            scores = np.asarray(raw_scores, dtype=np.float64).reshape(-1)
        except (TypeError, ValueError) as exc:
            raise RerankerError("Cross-encoder returned invalid scores.") from exc
        return scores.tolist()
