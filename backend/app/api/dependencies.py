import hmac
from collections.abc import AsyncIterator
from functools import lru_cache
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.answering.provider import LLMProvider
from app.answering.service import RAGAnswerService, create_rag_answer_service
from app.core.config import Settings, settings
from app.db.session import get_db_session
from app.embeddings.service import QwenEmbeddingService
from app.retrieval.advanced import AdvancedRetrievalService
from app.retrieval.factory import create_advanced_retrieval_service

bearer_scheme = HTTPBearer(auto_error=False)
DatabaseSession = Annotated[AsyncSession, Depends(get_db_session)]


def get_settings() -> Settings:
    return settings


async def get_current_owner(
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(bearer_scheme),
    ],
    configured: Annotated[Settings, Depends(get_settings)],
) -> UUID:
    """Authenticate the configured single-owner API principal."""

    if (
        configured.api_bearer_token is None
        or not configured.api_bearer_token.get_secret_value().strip()
        or configured.api_owner_id is None
    ):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "api_auth_not_configured",
                "message": "API authentication is not configured.",
            },
        )
    expected = configured.api_bearer_token.get_secret_value()
    supplied = credentials.credentials if credentials is not None else ""
    if (
        credentials is None
        or credentials.scheme.casefold() != "bearer"
        or not hmac.compare_digest(
            supplied.encode("utf-8"),
            expected.encode("utf-8"),
        )
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "authentication_required",
                "message": "A valid bearer token is required.",
            },
            headers={"WWW-Authenticate": "Bearer"},
        )
    return configured.api_owner_id


@lru_cache
def get_embedding_service() -> QwenEmbeddingService:
    """Return one lazy-loaded embedding service per API process."""

    return QwenEmbeddingService()


async def get_rag_services(
    configured: Annotated[Settings, Depends(get_settings)],
    embedding_service: Annotated[
        QwenEmbeddingService,
        Depends(get_embedding_service),
    ],
) -> AsyncIterator[tuple[AdvancedRetrievalService, RAGAnswerService]]:
    """Construct request-scoped provider services and close provider resources."""

    if configured.llm_provider.casefold() != "openai":
        from app.answering.errors import LLMConfigurationError

        raise LLMConfigurationError(
            f"Unsupported LLM provider: {configured.llm_provider}."
        )
    from app.answering.providers.openai import create_openai_provider

    provider: LLMProvider = create_openai_provider(configured)
    answer_service = create_rag_answer_service(configured, provider)
    retrieval_service = create_advanced_retrieval_service(
        configured,
        embedding_service,
        provider=provider,
    )
    try:
        yield retrieval_service, answer_service
    finally:
        await answer_service.aclose()
