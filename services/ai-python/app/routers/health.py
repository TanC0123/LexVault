"""服务健康检查与异步文档摄取 Worker 手动触发管理端点。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Request

from app.config import Settings, get_settings
from app.schemas import ApiResponse, IngestPollResult
from app.security import AuthenticatedLawyer, get_current_lawyer
from app.workers.doc_ingest_worker import DocumentIngestWorker
from app.xray import record_trace

router = APIRouter(prefix="/api/v1/ai", tags=["Health & Ingestion Worker"])


@router.get("/health", response_model=ApiResponse[dict[str, Any]])
async def health(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> ApiResponse[dict[str, Any]]:
    db = request.app.state.db
    redis = request.app.state.redis
    worker: DocumentIngestWorker = request.app.state.ingest_worker
    embedder = request.app.state.embedder
    llm = request.app.state.llm

    pg_user = "unknown"
    async with db.plain_transaction() as conn:
        cur = await conn.execute("SELECT current_user")
        row = await cur.fetchone()
        if row:
            pg_user = row["current_user"]
    redis_ok = bool(await redis.ping())

    record_trace(
        sql_or_proc="SELECT current_user + REDIS PING",
        index_path="Health Check (lexvault_app NOBYPASSRLS)",
        rows_returned=1,
    )
    return ApiResponse.ok(
        {
            "service": "ai-python",
            "status": "UP",
            "postgres_db": settings.postgres_db,
            "postgres_user": pg_user,
            "redis_db": settings.redis_db,
            "redis_connected": redis_ok,
            "embedding_provider": embedder.provider_name,
            "embedding_dim": embedder.dim,
            "llm_provider": llm.provider_label,
            "outbox_stream": settings.outbox_stream_key,
            "worker_stats": {
                "processed": worker.total_processed,
                "succeeded": worker.total_succeeded,
                "failed": worker.total_failed,
            },
        }
    )


@router.post("/ingest/poll-once", response_model=ApiResponse[IngestPollResult])
async def trigger_ingest_poll(
    request: Request,
    _: AuthenticatedLawyer = Depends(get_current_lawyer),
) -> ApiResponse[IngestPollResult]:
    worker: DocumentIngestWorker = request.app.state.ingest_worker
    result = await worker.poll_once(count=20, block_ms=0)
    record_trace(
        sql_or_proc="XREADGROUP lexvault:doc_events -> INSERT document_chunks (ON CONFLICT DO NOTHING)",
        index_path="Redis Stream Consumer Group + RLS-bound Idempotent Ingest",
        rows_returned=result.processed,
    )
    return ApiResponse.ok(result)
