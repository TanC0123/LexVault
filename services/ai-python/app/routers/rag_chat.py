"""FastAPI routers for Temporal Hybrid Legal RAG (search, sync chat, SSE streaming chat, cache admin)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse

from app.schemas import (
    ApiResponse,
    RagChatRequest,
    RagChatResponse,
    RagSearchRequest,
    RagSearchResponse,
)
from app.security import AuthenticatedLawyer, get_current_lawyer
from app.services.rag_service import LegalRagService
from app.services.semantic_cache import SemanticCacheService

router = APIRouter(prefix="/api/v1/ai/rag", tags=["Temporal Legal RAG"])


def _get_rag_service(request: Request) -> LegalRagService:
    return request.app.state.rag_service


def _get_cache_service(request: Request) -> SemanticCacheService:
    return request.app.state.semantic_cache


@router.post("/search", response_model=ApiResponse[RagSearchResponse])
async def rag_search(
    body: RagSearchRequest,
    lawyer: AuthenticatedLawyer = Depends(get_current_lawyer),
    rag_service: LegalRagService = Depends(_get_rag_service),
) -> ApiResponse[RagSearchResponse]:
    result, _ = await rag_service.search(lawyer, body)
    return ApiResponse.ok(result)


@router.post("/chat", response_model=ApiResponse[RagChatResponse])
async def rag_chat(
    body: RagChatRequest,
    lawyer: AuthenticatedLawyer = Depends(get_current_lawyer),
    rag_service: LegalRagService = Depends(_get_rag_service),
) -> ApiResponse[RagChatResponse]:
    result = await rag_service.chat(lawyer, body)
    return ApiResponse.ok(result)


@router.post("/chat/stream")
async def rag_chat_stream(
    body: RagChatRequest,
    lawyer: AuthenticatedLawyer = Depends(get_current_lawyer),
    rag_service: LegalRagService = Depends(_get_rag_service),
) -> StreamingResponse:
    return StreamingResponse(
        rag_service.stream_chat_sse(lawyer, body),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


@router.delete("/cache", response_model=ApiResponse[dict[str, int]])
async def clear_semantic_cache(
    _: AuthenticatedLawyer = Depends(get_current_lawyer),
    cache: SemanticCacheService = Depends(_get_cache_service),
) -> ApiResponse[dict[str, int]]:
    deleted = await cache.clear_all()
    return ApiResponse.ok({"deleted_keys": deleted}, message="Semantic cache cleared")
