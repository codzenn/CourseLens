import logging
from collections.abc import Mapping
from contextlib import asynccontextmanager
from time import perf_counter
from typing import Annotated, Any

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from prometheus_client import (
    CONTENT_TYPE_LATEST,
    CollectorRegistry,
    Counter,
    Histogram,
    generate_latest,
)
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException
from starlette.responses import Response

from app.answering.errors import AnswerGenerationError, LLMConfigurationError
from app.api.dependencies import DatabaseSession, get_settings
from app.api.errors import APIError
from app.api.v1.router import router as api_v1_router
from app.core.config import Settings
from app.db.session import engine
from app.embeddings.errors import EmbeddingServiceError
from app.retrieval.query import QueryTransformationError

logger = logging.getLogger(__name__)


METRICS_REGISTRY = CollectorRegistry(auto_describe=True)
HTTP_REQUESTS = Counter(
    "courselens_http_requests_total",
    "HTTP requests served by CourseLens.",
    ("method", "route", "status"),
    registry=METRICS_REGISTRY,
)
HTTP_REQUEST_DURATION = Histogram(
    "courselens_http_request_duration_seconds",
    "HTTP request duration in seconds.",
    ("method", "route"),
    registry=METRICS_REGISTRY,
)


@asynccontextmanager
async def lifespan(_: FastAPI):
    try:
        yield
    finally:
        await engine.dispose()


app = FastAPI(
    title="CourseLens API",
    description="AI-powered course knowledge assistant",
    version="0.1.0",
    openapi_url="/api/v1/openapi.json",
    docs_url="/api/v1/docs",
    redoc_url="/api/v1/redoc",
    lifespan=lifespan,
)
app.include_router(api_v1_router, prefix="/api/v1")


@app.middleware("http")
async def observe_http_request(request: Request, call_next):
    started_at = perf_counter()
    response = await call_next(request)
    route = getattr(request.scope.get("route"), "path", "unmatched")
    duration = perf_counter() - started_at
    HTTP_REQUESTS.labels(request.method, route, str(response.status_code)).inc()
    HTTP_REQUEST_DURATION.labels(request.method, route).observe(duration)
    return response


def _error_response(
    status_code: int,
    code: str,
    message: str,
    details: list[dict[str, Any]] | None = None,
    headers: Mapping[str, str] | None = None,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "details": details or [],
            }
        },
        headers=headers,
    )


@app.exception_handler(APIError)
async def handle_api_error(_: Request, exc: APIError) -> JSONResponse:
    return _error_response(
        exc.status_code,
        exc.code,
        exc.message,
        exc.details,
        exc.headers,
    )


@app.exception_handler(RequestValidationError)
async def handle_request_validation_error(
    _: Request,
    exc: RequestValidationError,
) -> JSONResponse:
    return _error_response(
        422,
        "request_validation_failed",
        "Request validation failed.",
        [
            {
                "location": list(error["loc"]),
                "message": error["msg"],
                "type": error["type"],
            }
            for error in exc.errors()
        ],
    )


@app.exception_handler(StarletteHTTPException)
async def handle_http_error(
    _: Request,
    exc: StarletteHTTPException,
) -> JSONResponse:
    if isinstance(exc.detail, dict):
        code = str(exc.detail.get("code", "http_error"))
        message = str(exc.detail.get("message", "The request could not be completed."))
    else:
        code = "http_error"
        message = str(exc.detail)
    return _error_response(
        exc.status_code,
        code,
        message,
        headers=exc.headers,
    )


@app.exception_handler(IntegrityError)
async def handle_integrity_error(_: Request, exc: IntegrityError) -> JSONResponse:
    logger.info("Database constraint rejected an API operation.")
    return _error_response(
        409,
        "resource_conflict",
        "The requested change conflicts with existing course data.",
    )


@app.exception_handler(AnswerGenerationError)
async def handle_answer_generation_error(
    _: Request,
    exc: AnswerGenerationError,
) -> JSONResponse:
    if isinstance(exc, LLMConfigurationError):
        status_code = 503
        code = "answer_provider_not_configured"
        message = "The answer-generation provider is not configured."
    else:
        status_code = 502
        code = "answer_generation_failed"
        message = "Unable to generate a grounded answer."
    logger.warning("Grounded answer request failed: %s", type(exc).__name__)
    return _error_response(status_code, code, message)


@app.exception_handler(EmbeddingServiceError)
async def handle_embedding_error(
    _: Request, exc: EmbeddingServiceError
) -> JSONResponse:
    logger.warning("Embedding request failed: %s", type(exc).__name__)
    return _error_response(
        503,
        "embedding_service_unavailable",
        "The transcript embedding service is unavailable.",
    )


@app.exception_handler(QueryTransformationError)
async def handle_query_transformation_error(
    _: Request,
    exc: QueryTransformationError,
) -> JSONResponse:
    logger.warning("Course query transformation failed.")
    return _error_response(
        502,
        "query_transformation_failed",
        "Unable to transform the course question for retrieval.",
    )


@app.exception_handler(Exception)
async def handle_unexpected_error(_: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled CourseLens API error", exc_info=exc)
    return _error_response(
        500,
        "internal_error",
        "The request could not be completed.",
    )


@app.get("/health", tags=["Health"])
@app.get("/health/live", tags=["Health"], include_in_schema=False)
async def health_check() -> dict[str, str]:
    return {
        "status": "healthy",
        "service": "courselens-api",
        "version": "0.1.0",
    }


@app.get("/health/ready", tags=["Health"], response_model=None)
async def readiness_check(
    session: DatabaseSession,
    configured: Annotated[Settings, Depends(get_settings)],
) -> Response | dict[str, str]:
    if not all(
        (
            configured.oidc_issuer,
            configured.oidc_audience,
            configured.oidc_jwks_url,
        )
    ):
        return JSONResponse(
            content={
                "status": "not_ready",
                "reason": "authentication_not_configured",
            },
            status_code=503,
        )
    try:
        await session.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        logger.warning("Readiness database check failed: %s", type(exc).__name__)
        return JSONResponse(
            content={"status": "not_ready", "reason": "database_unavailable"},
            status_code=503,
        )
    return {
        "status": "ready",
        "service": "courselens-api",
    }


@app.get("/internal/metrics", include_in_schema=False)
async def metrics() -> Response:
    return Response(
        generate_latest(METRICS_REGISTRY),
        media_type=CONTENT_TYPE_LATEST,
    )
