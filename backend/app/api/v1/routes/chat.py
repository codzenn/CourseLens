import json
import logging
from collections.abc import AsyncIterator
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import StreamingResponse

from app.answering.models import GroundedAnswer
from app.answering.service import RAGAnswerService
from app.api.dependencies import (
    DatabaseSession,
    get_current_owner,
    get_rag_services,
    get_settings,
)
from app.api.errors import APIError
from app.api.rate_limit import enforce_rate_limit
from app.api.schemas import (
    COMMON_API_RESPONSES,
    APIResponse,
    ChatMessageResponse,
    ChatRequest,
    ChatResponse,
    ConversationResponse,
)
from app.api.services.chat import ChatApplicationService
from app.core.config import Settings
from app.retrieval.advanced import AdvancedRetrievalService

logger = logging.getLogger(__name__)
router = APIRouter(
    tags=["Chat"],
    responses=COMMON_API_RESPONSES,
)


def _chat_service(
    services: tuple[AdvancedRetrievalService, RAGAnswerService],
) -> ChatApplicationService:
    return ChatApplicationService(
        retrieval_service=services[0],
        answer_service=services[1],
    )


def _sse_event(event: str, data: object) -> str:
    serialized = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return f"event: {event}\ndata: {serialized}\n\n"


@router.post(
    "/courses/{course_id}/chat",
    response_model=APIResponse[ChatResponse],
    summary="Ask a course question",
    description=(
        "Retrieves evidence only from the owned course, generates a grounded answer, "
        "and persists the user/assistant turn."
    ),
    responses={
        401: {"description": "Authentication required."},
        404: {"description": "Course, lesson, or conversation not found."},
        502: {"description": "Grounded answer provider failed."},
    },
)
async def chat(
    course_id: UUID,
    request: ChatRequest,
    session: DatabaseSession,
    owner_id: Annotated[UUID, Depends(get_current_owner)],
    services: Annotated[
        tuple[AdvancedRetrievalService, RAGAnswerService],
        Depends(get_rag_services),
    ],
    configured: Annotated[Settings, Depends(get_settings)],
) -> APIResponse[ChatResponse]:
    await enforce_rate_limit(
        session,
        owner_id,
        "chat",
        configured.api_chat_rate_limit_per_minute,
    )
    conversation_id, answer = await _chat_service(services).ask(
        session,
        owner_id,
        course_id,
        request,
    )
    return APIResponse(
        data=ChatResponse(conversation_id=conversation_id, answer=answer)
    )


@router.post(
    "/courses/{course_id}/chat/stream",
    summary="Ask a course question over SSE",
    description=(
        "Sends progress, then the complete grounded answer and final verified "
        "citations. Answer text is not emitted before citation validation."
    ),
    responses={
        200: {
            "description": "Server-Sent Events: status, answer, citations, done, or error.",
            "content": {
                "text/event-stream": {
                    "example": (
                        'event: status\\ndata: {"status":"generating"}\\n\\n'
                        'event: answer\\ndata: {"conversation_id":"...","answer":{...}}\\n\\n'
                        'event: citations\\ndata: [{"chunk_id":"...","start_ms":0}]\\n\\n'
                        "event: done\\ndata: {}\\n\\n"
                    )
                }
            },
        }
    },
)
async def stream_chat(
    course_id: UUID,
    chat_request: ChatRequest,
    request: Request,
    session: DatabaseSession,
    owner_id: Annotated[UUID, Depends(get_current_owner)],
    services: Annotated[
        tuple[AdvancedRetrievalService, RAGAnswerService],
        Depends(get_rag_services),
    ],
    configured: Annotated[Settings, Depends(get_settings)],
) -> StreamingResponse:
    async def events() -> AsyncIterator[str]:
        if await request.is_disconnected():
            return
        yield _sse_event("status", {"status": "generating"})
        try:
            await enforce_rate_limit(
                session,
                owner_id,
                "chat",
                configured.api_chat_rate_limit_per_minute,
            )
            conversation_id, answer = await _chat_service(services).ask(
                session,
                owner_id,
                course_id,
                chat_request,
            )
        except APIError as exc:
            yield _sse_event(
                "error",
                {"code": exc.code, "message": exc.message},
            )
            return
        except Exception:
            logger.exception("Streaming course answer generation failed.")
            yield _sse_event(
                "error",
                {
                    "code": "answer_generation_failed",
                    "message": "Unable to generate a grounded answer.",
                },
            )
            return

        payload = ChatResponse(
            conversation_id=conversation_id,
            answer=answer,
        ).model_dump(mode="json")
        yield _sse_event("answer", payload)
        yield _sse_event(
            "citations",
            [source.model_dump(mode="json") for source in answer.sources],
        )
        yield _sse_event("done", {})

    return StreamingResponse(
        events(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.get(
    "/conversations/{conversation_id}",
    response_model=APIResponse[ConversationResponse],
    summary="Get conversation details",
)
async def get_conversation(
    conversation_id: UUID,
    session: DatabaseSession,
    owner_id: Annotated[UUID, Depends(get_current_owner)],
) -> APIResponse[ConversationResponse]:
    conversation = await ChatApplicationService().get_conversation(
        session,
        owner_id,
        conversation_id,
    )
    return APIResponse(data=ConversationResponse.model_validate(conversation))


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=APIResponse[list[ChatMessageResponse]],
    summary="List conversation messages",
)
async def list_conversation_messages(
    conversation_id: UUID,
    session: DatabaseSession,
    owner_id: Annotated[UUID, Depends(get_current_owner)],
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> APIResponse[list[ChatMessageResponse]]:
    _, messages = await ChatApplicationService().list_messages(
        session,
        owner_id,
        conversation_id,
        offset=offset,
        limit=limit,
    )
    return APIResponse(
        data=[
            ChatMessageResponse(
                id=message.id,
                sequence_number=message.sequence_number,
                role=message.role,
                content=message.content,
                answer=(
                    GroundedAnswer.model_validate(message.answer_payload)
                    if message.answer_payload is not None
                    else None
                ),
                created_at=message.created_at,
            )
            for message in messages
        ]
    )
