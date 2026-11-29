import logging
from collections.abc import Mapping
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.answering.errors import AnswerGenerationError, LLMConfigurationError
from app.api.errors import APIError
from app.api.v1.router import router as api_v1_router
from app.embeddings.errors import EmbeddingServiceError
from app.retrieval.query import QueryTransformationError

logger = logging.getLogger(__name__)

app = FastAPI(
    title="CourseLens API",
    description="AI-powered course knowledge assistant",
    version="0.1.0",
    openapi_url="/api/v1/openapi.json",
    docs_url="/api/v1/docs",
    redoc_url="/api/v1/redoc",
)
app.include_router(api_v1_router, prefix="/api/v1")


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
async def health_check():
    return {
        "status": "healthy",
        "service": "courselens-api",
        "version": "0.1.0",
    }
