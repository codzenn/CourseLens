from typing import TYPE_CHECKING

from app.answering.errors import LLMConfigurationError
from app.answering.provider import LLMProvider
from app.embeddings.service import QwenEmbeddingService
from app.observability.traces import JsonlTraceSink
from app.retrieval.advanced import (
    AdvancedRetrievalConfig,
    AdvancedRetrievalService,
)
from app.retrieval.config import RetrievalConfig
from app.retrieval.hybrid import HybridRetrievalConfig, HybridRetrievalService
from app.retrieval.query import QueryTransformer
from app.retrieval.reranker import (
    CrossEncoderRerankerConfig,
    SentenceTransformersCrossEncoderReranker,
)
from app.retrieval.service import TranscriptRetrievalService

if TYPE_CHECKING:
    from app.core.config import Settings


def create_advanced_retrieval_service(
    settings: Settings,
    embedding_service: QwenEmbeddingService,
    *,
    provider: LLMProvider | None = None,
) -> AdvancedRetrievalService:
    """Construct retrieval components from application settings."""

    if settings.retrieval_query_transformation_enabled and provider is None:
        raise LLMConfigurationError(
            "Inject an LLMProvider to enable query transformation."
        )

    dense_service = TranscriptRetrievalService(
        embedding_service=embedding_service,
        config=RetrievalConfig(top_k=settings.retrieval_top_k),
    )
    hybrid_service = HybridRetrievalService(
        dense_service=dense_service,
        config=HybridRetrievalConfig(
            top_k=settings.retrieval_top_k,
            candidate_pool_size=settings.retrieval_candidate_pool_size,
            rrf_constant=settings.retrieval_rrf_constant,
            dense_weight=settings.retrieval_dense_weight,
            lexical_weight=settings.retrieval_lexical_weight,
        ),
    )
    reranker = (
        SentenceTransformersCrossEncoderReranker(
            CrossEncoderRerankerConfig(
                model_name=settings.retrieval_reranker_model,
                device=settings.retrieval_reranker_device,
                batch_size=settings.retrieval_reranker_batch_size,
            )
        )
        if settings.retrieval_reranking_enabled
        else None
    )
    trace_sink = (
        JsonlTraceSink(
            settings.rag_trace_path,
            include_content=settings.rag_trace_include_content,
        )
        if settings.rag_trace_enabled
        else None
    )
    return AdvancedRetrievalService(
        hybrid_service,
        config=AdvancedRetrievalConfig(
            strategy=settings.retrieval_strategy,
            top_k=settings.retrieval_top_k,
            candidate_pool_size=settings.retrieval_candidate_pool_size,
            reranking_enabled=settings.retrieval_reranking_enabled,
            max_correction_attempts=settings.retrieval_max_correction_attempts,
            minimum_evidence_similarity=(
                settings.retrieval_minimum_evidence_similarity
            ),
            minimum_reranker_score=settings.retrieval_minimum_reranker_score,
        ),
        query_transformer=QueryTransformer(
            provider,
            enabled=settings.retrieval_query_transformation_enabled,
            decompose_multi_part=settings.retrieval_query_decomposition_enabled,
            max_history_characters=settings.retrieval_query_history_character_limit,
        ),
        reranker=reranker,
        trace_sink=trace_sink,
    )
