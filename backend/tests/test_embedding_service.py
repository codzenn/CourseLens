import numpy as np
import pytest

from app.embeddings import (
    EmbeddingConfig,
    EmbeddingServiceError,
    QwenEmbeddingService,
)
from app.embeddings.config import EMBEDDING_DIMENSION


class FakeTokenizer:
    """Fake tokenizer for unit testing."""

    def encode(self, text, add_special_tokens=True):
        tokens = text.split()

        if add_special_tokens:
            return [101, *range(len(tokens)), 102]

        return list(range(len(tokens)))


class FakeEmbeddingModel:
    """Fake embedding model for service testing."""

    def __init__(self, dimension=1024):
        self.dimension = dimension
        self.tokenizer = FakeTokenizer()

        self.last_query_call = None
        self.last_document_call = None

    def get_embedding_dimension(self):
        return self.dimension

    def _generate_vectors(self, count):
        vectors = np.zeros(
            (count, self.dimension),
            dtype=np.float32,
        )

        # Deliberately generate non-normalized vectors.
        vectors[:, 0] = 2.0

        return vectors

    def encode_document(self, texts, **kwargs):
        self.last_document_call = {
            "texts": texts,
            **kwargs,
        }

        return self._generate_vectors(len(texts))

    def encode_query(self, texts, **kwargs):
        self.last_query_call = {
            "texts": texts,
            **kwargs,
        }

        return self._generate_vectors(len(texts))


def test_embedding_config_defaults():
    config = EmbeddingConfig()

    assert config.model_name == "Qwen/Qwen3-Embedding-0.6B"
    assert config.embedding_dimension == EMBEDDING_DIMENSION
    assert config.device == "auto"
    assert config.normalize_embeddings is True


def test_embedding_dimension_cannot_diverge_from_vector_storage():
    with pytest.raises(ValueError):
        EmbeddingConfig(embedding_dimension=768)


def test_model_initialization_is_lazy():
    service = QwenEmbeddingService()

    assert service._model is None


def test_auto_device_prefers_mps_when_cuda_is_unavailable(monkeypatch):
    import torch

    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    monkeypatch.setattr(torch.backends.mps, "is_available", lambda: True)

    assert QwenEmbeddingService._resolve_device() == "mps"


def test_auto_device_falls_back_to_cpu(monkeypatch):
    import torch

    monkeypatch.setattr(torch.cuda, "is_available", lambda: False)
    monkeypatch.setattr(torch.backends.mps, "is_available", lambda: False)

    assert QwenEmbeddingService._resolve_device() == "cpu"


def test_model_loading_failure_is_controlled(monkeypatch):
    import sys
    from types import SimpleNamespace

    def fail_to_load(*args, **kwargs):
        raise RuntimeError("model unavailable")

    monkeypatch.setitem(
        sys.modules,
        "sentence_transformers",
        SimpleNamespace(SentenceTransformer=fail_to_load),
    )

    service = QwenEmbeddingService()

    with pytest.raises(EmbeddingServiceError, match="Unable to load"):
        _ = service.model


def test_service_generates_document_embeddings():
    model = FakeEmbeddingModel()

    service = QwenEmbeddingService(model=model)

    embeddings = service.embed_documents(
        [
            "Node.js is a JavaScript runtime.",
            "Express is a web framework.",
        ]
    )

    assert embeddings.shape == (2, 1024)
    assert embeddings.dtype == np.float32

    assert model.last_document_call["texts"] == [
        "Node.js is a JavaScript runtime.",
        "Express is a web framework.",
    ]

    assert model.last_document_call["normalize_embeddings"] is True

    assert np.allclose(
        np.linalg.norm(embeddings, axis=1),
        1.0,
        atol=1e-6,
    )


def test_service_generates_query_embedding():
    model = FakeEmbeddingModel()

    service = QwenEmbeddingService(model=model)

    embedding = service.embed_query("What is Node.js?")

    assert embedding.shape == (1024,)
    assert embedding.dtype == np.float32

    assert model.last_query_call["texts"] == ["What is Node.js?"]

    assert model.last_query_call["normalize_embeddings"] is True

    assert np.isclose(
        np.linalg.norm(embedding),
        1.0,
        atol=1e-6,
    )


def test_service_exposes_qwen_tokenizer():
    model = FakeEmbeddingModel()

    service = QwenEmbeddingService(model=model)

    count = service.token_counter.count_tokens("Node.js is a runtime.")

    assert count == 6


def test_service_rejects_wrong_model_dimension():
    model = FakeEmbeddingModel(dimension=768)

    with pytest.raises(EmbeddingServiceError):
        QwenEmbeddingService(model=model)


def test_service_rejects_empty_document_input():
    service = QwenEmbeddingService(model=FakeEmbeddingModel())

    with pytest.raises(EmbeddingServiceError):
        service.embed_documents([])


def test_service_rejects_empty_query():
    service = QwenEmbeddingService(model=FakeEmbeddingModel())

    with pytest.raises(EmbeddingServiceError):
        service.embed_query("   ")


def test_service_rejects_invalid_embedding_values():
    model = FakeEmbeddingModel()

    def invalid_embedding(texts, **kwargs):
        return np.full(
            (len(texts), 1024),
            np.nan,
            dtype=np.float32,
        )

    model.encode_document = invalid_embedding

    service = QwenEmbeddingService(model=model)

    with pytest.raises(EmbeddingServiceError):
        service.embed_documents(["Test document"])


def test_service_rejects_invalid_embedding_shape():
    model = FakeEmbeddingModel()

    def wrong_shape(texts, **kwargs):
        return np.ones((len(texts), 768), dtype=np.float32)

    model.encode_document = wrong_shape
    service = QwenEmbeddingService(model=model)

    with pytest.raises(EmbeddingServiceError, match="Expected embedding shape"):
        service.embed_documents(["Test document"])


def test_service_normalizes_document_embeddings():
    service = QwenEmbeddingService(model=FakeEmbeddingModel())

    embeddings = service.embed_documents(["Node.js is a JavaScript runtime."])

    norms = np.linalg.norm(
        embeddings.astype(np.float64),
        axis=1,
    )

    assert np.allclose(
        norms,
        1.0,
        atol=1e-6,
    )


def test_service_normalizes_query_embeddings():
    service = QwenEmbeddingService(model=FakeEmbeddingModel())

    embedding = service.embed_query("What is Node.js?")

    norm = np.linalg.norm(embedding.astype(np.float64))

    assert np.isclose(
        norm,
        1.0,
        atol=1e-6,
    )


def test_service_rejects_zero_length_embeddings():
    model = FakeEmbeddingModel()

    def zero_embedding(texts, **kwargs):
        return np.zeros(
            (len(texts), 1024),
            dtype=np.float32,
        )

    model.encode_document = zero_embedding

    service = QwenEmbeddingService(model=model)

    with pytest.raises(
        EmbeddingServiceError,
        match="zero-length",
    ):
        service.embed_documents(["Test document"])
