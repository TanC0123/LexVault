"""LexVault Python AI 引擎 FastAPI 应用入口。"""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from redis.asyncio import Redis

from app.agents.case_review_agent import CaseReviewAgent
from app.config import Settings, get_settings
from app.db import DatabaseManager
from app.providers.embedding import get_embedding_provider
from app.providers.llm import LLMClient
from app.routers import agent, benchmarks, health, rag_chat
from app.schemas import ApiResponse
from app.services.rag_service import LegalRagService
from app.services.semantic_cache import SemanticCacheService
from app.workers.doc_ingest_worker import DocumentIngestWorker
from app.xray import EngineTraceMiddleware, HEADER_NAME

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger("lexvault.main")


def create_app(settings_override: Optional[Settings] = None) -> FastAPI:
    settings = settings_override or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db = DatabaseManager(settings)
        await db.open()
        redis = Redis(
            host=settings.redis_host,
            port=settings.redis_port,
            db=settings.redis_db,
            password=settings.redis_password or None,
            decode_responses=True,
        )
        embedder = get_embedding_provider(settings)
        llm = LLMClient(settings)
        semantic_cache = SemanticCacheService(redis=redis, settings=settings)
        rag_service = LegalRagService(
            db=db, embedder=embedder, llm=llm, cache=semantic_cache
        )
        review_agent = CaseReviewAgent(db=db, rag_service=rag_service, llm=llm)
        ingest_worker = DocumentIngestWorker(
            settings=settings, db=db, redis=redis, embedder=embedder
        )

        app.state.settings = settings
        app.state.db = db
        app.state.redis = redis
        app.state.embedder = embedder
        app.state.llm = llm
        app.state.semantic_cache = semantic_cache
        app.state.rag_service = rag_service
        app.state.case_review_agent = review_agent
        app.state.ingest_worker = ingest_worker

        stop_event = asyncio.Event()
        worker_task: Optional[asyncio.Task] = None
        if settings.worker_autostart:
            worker_task = asyncio.create_task(ingest_worker.run_forever(stop_event))
            logger.info("Background DocumentIngestWorker started")

        try:
            yield
        finally:
            stop_event.set()
            if worker_task is not None:
                worker_task.cancel()
                try:
                    await worker_task
                except asyncio.CancelledError:
                    pass
            await redis.aclose()
            await db.close()
            logger.info("LexVault AI Engine shut down cleanly")

    app = FastAPI(
        title="LexVault AI Engine",
        version="0.3.0",
        description=(
            "PostgreSQL 17 Multi-Model Temporal Hybrid Legal RAG, Redis Semantic Cache, "
            "Outbox Document Ingestion Worker, and PG-Checkpointed HITL Case Review Agent."
        ),
        lifespan=lifespan,
    )

    # CORS 跨域配置，与 Sprint 2 Java core-java 服务及 Sprint 4 React Vite 前端（5173 端口）保持对齐
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:15173",
            "http://127.0.0.1:15173",
            "http://localhost:3000",
            "http://127.0.0.1:3000",
        ],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=[HEADER_NAME],
    )
    app.add_middleware(EngineTraceMiddleware)

    @app.exception_handler(HTTPException)
    async def http_exception_handler(_: Request, exc: HTTPException) -> JSONResponse:
        if isinstance(exc.detail, dict):
            code = str(exc.detail.get("code", f"HTTP_{exc.status_code}"))
            message = str(exc.detail.get("message", exc.detail))
        else:
            code = f"HTTP_{exc.status_code}"
            message = str(exc.detail)
        return JSONResponse(
            status_code=exc.status_code,
            content=ApiResponse.fail(code=code, message=message).model_dump(mode="json"),
        )

    app.include_router(health.router)
    app.include_router(rag_chat.router)
    app.include_router(agent.router)
    app.include_router(benchmarks.router)
    return app


app = create_app()
