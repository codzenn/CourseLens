import logging
from collections.abc import AsyncIterator
from functools import lru_cache
from typing import Annotated
from uuid import UUID

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.ext.asyncio import AsyncSession

from app.answering.provider import LLMProvider
from app.answering.service import RAGAnswerService, create_rag_answer_service
from app.api.oidc import get_oidc_verifier, resolve_user_id
from app.api.rate_limit import enforce_rate_limit
from app.core.config import Settings, settings
from app.db.session import get_db_session
from app.embeddings.service import QwenEmbeddingService
from app.retrieval.advanced import AdvancedRetrievalService
from app.retrieval.factory import create_advanced_retrieval_service

logger = logging.getLogger(__name__)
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
    session: DatabaseSession,
) -> UUID:
    """Authenticate a JWT and resolve its issuer/subject to a local user."""

    if (
        configured.oidc_issuer is None
        or configured.oidc_audience is None
        or configured.oidc_jwks_url is None
    ):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "oidc_auth_not_configured",
                "message": "OIDC authentication is not configured.",
            },
        )
    if credentials is None or credentials.scheme.casefold() != "bearer":
        logger.info("OIDC authentication rejected because bearer credentials are missing.")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "code": "authentication_required",
                "message": "A valid bearer access token is required.",
            },
            headers={"WWW-Authenticate": "Bearer"},
        )
    try:
        verifier = get_oidc_verifier(
            configured.oidc_issuer,
            configured.oidc_audience,
            configured.oidc_jwks_url,
            tuple(configured.oidc_allowed_algorithms),
            configured.oidc_clock_skew_seconds,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "code": "oidc_auth_not_configured",
                "message": "OIDC authentication is not configured correctly.",
            },
        ) from exc
    subject = await verifier.verify(credentials.credentials)
    user = await resolve_user_id(session, configured.oidc_issuer, subject)
    await enforce_rate_limit(
        session,
        user.id,
        "api",
        configured.api_rate_limit_per_minute,
    )
    return user.id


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
