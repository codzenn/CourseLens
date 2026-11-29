from collections.abc import Sequence
from typing import Any

import numpy as np
import torch
from numpy.typing import NDArray

from app.embeddings.config import EmbeddingConfig
from app.embeddings.errors import EmbeddingServiceError
from app.embeddings.tokenizer import QwenTokenizerAdapter


class QwenEmbeddingService:
    """Generates document and query embeddings using Qwen3."""

    def __init__(
        self,
        config: EmbeddingConfig | None = None,
        model: Any | None = None,
    ) -> None:
        self.config = config or EmbeddingConfig()

        self._model = model
        self._tokenizer_adapter: QwenTokenizerAdapter | None = None

        if self._model is not None:
            self._validate_model_dimension(self._model)

    @staticmethod
    def _resolve_device() -> str:
        """Select the best available inference device."""

        if torch.cuda.is_available():
            return "cuda"

        if torch.backends.mps.is_available():
            return "mps"

        return "cpu"

    @property
    def model(self) -> Any:
        """Load the model lazily and reuse it."""

        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer

                device = (
                    self.config.device
                    if self.config.device != "auto"
                    else self._resolve_device()
                )

                self._model = SentenceTransformer(
                    self.config.model_name,
                    device=device,
                )

                self._validate_model_dimension(self._model)

            except Exception as exc:
                self._model = None

                if isinstance(exc, EmbeddingServiceError):
                    raise

                raise EmbeddingServiceError(
                    "Unable to load the Qwen embedding model."
                ) from exc

        return self._model

    def _validate_model_dimension(self, model: Any) -> None:
        """Verify the model's output dimension."""

        actual_dimension = model.get_embedding_dimension()

        if actual_dimension != self.config.embedding_dimension:
            raise EmbeddingServiceError(
                f"Expected {self.config.embedding_dimension} dimensions, "
                f"but received {actual_dimension}."
            )

    @property
    def token_counter(self) -> QwenTokenizerAdapter:
        """Expose the tokenizer to the chunking pipeline."""

        if self._tokenizer_adapter is None:
            self._tokenizer_adapter = QwenTokenizerAdapter(self.model.tokenizer)

        return self._tokenizer_adapter

    @staticmethod
    def _validate_texts(
        texts: Sequence[str],
    ) -> list[str]:
        """Validate embedding inputs."""

        if isinstance(texts, str) or not texts:
            raise EmbeddingServiceError("At least one text input is required.")

        validated = []

        for text in texts:
            if not isinstance(text, str) or not text.strip():
                raise EmbeddingServiceError(
                    "Embedding inputs must be non-empty strings."
                )

            validated.append(text.strip())

        return validated

    def _validate_embeddings(
        self,
        embeddings: NDArray[np.float32],
        expected_rows: int,
    ) -> NDArray[np.float32]:
        """Validate and normalize generated embeddings."""

        vectors = np.asarray(
            embeddings,
            dtype=np.float32,
        )

        expected_shape = (
            expected_rows,
            self.config.embedding_dimension,
        )

        if vectors.shape != expected_shape:
            raise EmbeddingServiceError(
                f"Expected embedding shape {expected_shape}, "
                f"but received {vectors.shape}."
            )

        if not np.isfinite(vectors).all():
            raise EmbeddingServiceError("Generated embeddings contain invalid values.")

        # Normalize using float64 for numerical stability.
        vectors_64 = vectors.astype(np.float64)

        norms = np.linalg.norm(
            vectors_64,
            axis=1,
            keepdims=True,
        )

        if not np.isfinite(norms).all() or np.any(norms <= 0):
            raise EmbeddingServiceError(
                "Cannot normalize zero-length or invalid embeddings."
            )

        vectors = (vectors_64 / norms).astype(np.float32)

        return vectors

    def embed_documents(
        self,
        texts: Sequence[str],
    ) -> NDArray[np.float32]:
        """Generate embeddings for transcript chunks."""

        validated_texts = self._validate_texts(texts)

        try:
            embeddings = self.model.encode_document(
                validated_texts,
                batch_size=self.config.batch_size,
                normalize_embeddings=self.config.normalize_embeddings,
                convert_to_numpy=True,
                show_progress_bar=False,
            )

            return self._validate_embeddings(
                embeddings,
                expected_rows=len(validated_texts),
            )

        except EmbeddingServiceError:
            raise

        except Exception as exc:
            raise EmbeddingServiceError(
                "Document embedding generation failed."
            ) from exc

    def embed_query(
        self,
        query: str,
    ) -> NDArray[np.float32]:
        """Generate an embedding for a student question."""

        validated_query = self._validate_texts([query])

        try:
            embeddings = self.model.encode_query(
                validated_query,
                batch_size=self.config.batch_size,
                normalize_embeddings=self.config.normalize_embeddings,
                convert_to_numpy=True,
                show_progress_bar=False,
            )

            vectors = self._validate_embeddings(
                embeddings,
                expected_rows=1,
            )

            return vectors[0]

        except EmbeddingServiceError:
            raise

        except Exception as exc:
            raise EmbeddingServiceError("Query embedding generation failed.") from exc
