"""基于 Redis Stream（`lexvault:doc_events`）的异步文档摄取与向量化索引 Worker。

严格安全性与幂等性不变量：
1. 仅允许以非特权账号 `lexvault_app`（NOBYPASSRLS）连接 PostgreSQL。
2. 在数据库事务内基于事件的 `(firm_id, uploaded_by)` 执行 `SET LOCAL`，
   确保对 `document_versions` 与 `document_chunks` 的每一次写入均严格通过 PostgreSQL FORCE RLS 校验。
3. 通过 `ON CONFLICT (version_id, page_no, para_index) DO NOTHING` 保证切片写入严格幂等。
4. 在同一事务内原子更新 `document_versions.index_status = 'INDEXED'` 与 `outbox_events.status = 'DONE'`，
   提交成功后再对 Redis Stream 消息执行 XACK 确认。
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from typing import Any, Optional

from redis.asyncio import Redis
from redis.exceptions import ResponseError

from app.config import Settings, get_settings
from app.db import DatabaseManager, format_pgvector, write_audit_log
from app.providers.embedding import EmbeddingProvider, get_embedding_provider
from app.providers.tokenizer import segment_for_index
from app.schemas import IngestPollResult
from app.workers.doc_parser import parse_document_file, resolve_storage_uri

logger = logging.getLogger("lexvault.worker.ingest")


class DocumentIngestWorker:
    def __init__(
        self,
        *,
        settings: Settings,
        db: DatabaseManager,
        redis: Redis,
        embedder: EmbeddingProvider,
    ) -> None:
        self._settings = settings
        self._db = db
        self._redis = redis
        self._embedder = embedder
        self._group_ready = False
        self.total_processed = 0
        self.total_succeeded = 0
        self.total_failed = 0

    async def ensure_consumer_group(self) -> None:
        if self._group_ready:
            return
        try:
            await self._redis.xgroup_create(
                name=self._settings.outbox_stream_key,
                groupname=self._settings.outbox_consumer_group,
                id="0",
                mkstream=True,
            )
            logger.info(
                "Created Redis Stream consumer group %s on %s",
                self._settings.outbox_consumer_group,
                self._settings.outbox_stream_key,
            )
        except ResponseError as exc:
            if "BUSYGROUP" not in str(exc):
                raise
        self._group_ready = True

    async def poll_once(self, count: int = 10, block_ms: int = 0) -> IngestPollResult:
        """单次消费当前待确认（pending）与新到达的 Redis Stream 消息（适用于确定性集成测试与手动 API 触发）。"""
        await self.ensure_consumer_group()
        stream_key = self._settings.outbox_stream_key
        group = self._settings.outbox_consumer_group
        consumer = self._settings.outbox_consumer_name

        # 先排空属于当前消费者的未确认历史消息（`0`），再拉取新投递消息（`>`）
        entries: list[tuple[str, dict[str, str]]] = []
        pending_resp = await self._redis.xreadgroup(
            groupname=group,
            consumername=consumer,
            streams={stream_key: "0"},
            count=count,
        )
        for _, msgs in pending_resp or []:
            entries.extend(msgs)

        remaining = count - len(entries)
        if remaining > 0:
            kwargs: dict[str, Any] = {
                "groupname": group,
                "consumername": consumer,
                "streams": {stream_key: ">"},
                "count": remaining,
            }
            if block_ms > 0:
                kwargs["block"] = block_ms
            new_resp = await self._redis.xreadgroup(**kwargs)
            for _, msgs in new_resp or []:
                entries.extend(msgs)

        details: list[dict[str, Any]] = []
        succeeded = 0
        failed = 0

        for msg_id, fields in entries:
            res = await self.process_stream_message(msg_id, fields)
            details.append(res)
            self.total_processed += 1
            if res["status"] in {"INDEXED", "SKIPPED"}:
                succeeded += 1
                self.total_succeeded += 1
                await self._redis.xack(stream_key, group, msg_id)
            else:
                failed += 1
                self.total_failed += 1
                # 对死信或不可恢复的异常消息执行 ACK，避免消费者组无限空转重试
                if res.get("ack_on_failure", False):
                    await self._redis.xack(stream_key, group, msg_id)

        return IngestPollResult(
            processed=len(entries),
            succeeded=succeeded,
            failed=failed,
            details=details,
        )

    async def process_stream_message(
        self, msg_id: str, fields: dict[str, Any]
    ) -> dict[str, Any]:
        """幂等处理单条 `DOC_VERSION_UPLOADED` Outbox 事件消息。"""
        t0 = time.perf_counter()
        event_id = str(fields.get("event_id", ""))
        event_type = str(fields.get("event_type", ""))
        raw_payload = fields.get("payload", "{}")

        if event_type and event_type != "DOC_VERSION_UPLOADED":
            return {
                "msg_id": msg_id,
                "event_id": event_id,
                "status": "SKIPPED",
                "reason": f"Unsupported event_type={event_type}",
            }

        try:
            payload = json.loads(raw_payload) if isinstance(raw_payload, str) else dict(raw_payload)
            firm_id = str(payload["firm_id"])
            case_id = str(payload["case_id"])
            doc_id = str(payload["doc_id"])
            version_id = str(payload["version_id"])
            file_name = str(payload.get("file_name", "document.txt"))
            uploaded_by = str(payload["uploaded_by"])
            storage_uri = str(payload["storage_uri"])
        except Exception as exc:
            logger.error("Malformed Outbox payload (msg_id=%s): %s", msg_id, exc)
            return {
                "msg_id": msg_id,
                "event_id": event_id,
                "status": "FAILED",
                "error": f"Malformed payload: {exc}",
                "ack_on_failure": True,
            }

        try:
            # 从非 RLS 表 `lawyers` 解析上传者的真实角色，使后续注入的 RLS GUC 与其实际权限完全一致
            uploader_role = await self._lookup_lawyer_role(uploaded_by)

            # 1. 在 RLS 约束下将 document_versions 状态标记为 PARSING
            async with self._db.rls_transaction(firm_id, uploaded_by, uploader_role) as conn:
                cur = await conn.execute(
                    """
                    UPDATE document_versions
                    SET index_status = 'PARSING'
                    WHERE version_id = %s
                      AND index_status <> 'INDEXED'
                    RETURNING version_id
                    """,
                    (version_id,),
                )
                await cur.fetchone()

            # 2. 文档解析 -> jieba 预分词 -> 1024 维向量编码（将 CPU/GPU 密集型计算放在数据库事务之外执行）
            file_path = resolve_storage_uri(storage_uri, self._settings.resolved_storage_dir)
            paragraphs = await asyncio.to_thread(parse_document_file, file_path, file_name)
            if not paragraphs:
                raise ValueError(f"No extractable text found in {file_name}")

            segmented_list = [segment_for_index(p.raw_content) for p in paragraphs]
            vectors = await asyncio.to_thread(
                self._embedder.embed_texts, [p.raw_content for p in paragraphs]
            )

            # 3. 在 RLS 事务内原子幂等写入 document_chunks，并同步更新 INDEXED、outbox DONE 及审计日志
            inserted_count = 0
            async with self._db.rls_transaction(firm_id, uploaded_by, uploader_role) as conn:
                for para, seg_text, vec in zip(paragraphs, segmented_list, vectors):
                    cur = await conn.execute(
                        """
                        INSERT INTO document_chunks (
                            firm_id, case_id, doc_id, version_id, is_latest_version,
                            page_no, para_index, raw_content, segmented_text, embedding, metadata
                        ) VALUES (
                            %s, %s, %s, %s, true,
                            %s, %s, %s, %s, %s::vector, %s::jsonb
                        )
                        ON CONFLICT (version_id, page_no, para_index) DO NOTHING
                        RETURNING chunk_id
                        """,
                        (
                            firm_id,
                            case_id,
                            doc_id,
                            version_id,
                            para.page_no,
                            para.para_index,
                            para.raw_content,
                            seg_text or para.raw_content,
                            format_pgvector(vec),
                            json.dumps(para.metadata, ensure_ascii=False),
                        ),
                    )
                    if await cur.fetchone() is not None:
                        inserted_count += 1

                await conn.execute(
                    """
                    UPDATE document_versions
                    SET index_status = 'INDEXED'
                    WHERE version_id = %s
                    """,
                    (version_id,),
                )

                if event_id:
                    await conn.execute(
                        """
                        UPDATE outbox_events
                        SET status = 'DONE', processed_at = now()
                        WHERE event_id = %s
                        """,
                        (event_id,),
                    )

                latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                await write_audit_log(
                    conn,
                    firm_id=firm_id,
                    lawyer_id=uploaded_by,
                    event_category="OUTBOX_INGEST",
                    sql_or_action=f"INGEST_DOC_VERSION:{file_name[:90]}",
                    latency_ms=latency_ms,
                    detail={
                        "event_id": event_id,
                        "doc_id": doc_id,
                        "version_id": version_id,
                        "total_paragraphs": len(paragraphs),
                        "inserted_chunks": inserted_count,
                        "idempotent_duplicates_skipped": len(paragraphs) - inserted_count,
                        "embedding_provider": self._embedder.provider_name,
                    },
                )

            logger.info(
                "Indexed version_id=%s (%s): paragraphs=%d, inserted=%d in %.1fms",
                version_id,
                file_name,
                len(paragraphs),
                inserted_count,
                latency_ms,
            )
            return {
                "msg_id": msg_id,
                "event_id": event_id,
                "version_id": version_id,
                "file_name": file_name,
                "status": "INDEXED",
                "total_paragraphs": len(paragraphs),
                "inserted_chunks": inserted_count,
                "latency_ms": latency_ms,
            }
        except Exception as exc:
            latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
            logger.exception("Document ingestion failed (event_id=%s, version_id=%s): %s", event_id, version_id, exc)
            await self._record_failure(
                firm_id=firm_id,
                uploaded_by=uploaded_by,
                version_id=version_id,
                event_id=event_id,
                error=str(exc),
                latency_ms=latency_ms,
            )
            return {
                "msg_id": msg_id,
                "event_id": event_id,
                "version_id": version_id,
                "status": "FAILED",
                "error": str(exc),
                "ack_on_failure": True,
            }

    async def _lookup_lawyer_role(self, lawyer_id: str) -> str:
        async with self._db.plain_transaction() as conn:
            cur = await conn.execute(
                "SELECT role FROM lawyers WHERE lawyer_id = %s", (lawyer_id,)
            )
            row = await cur.fetchone()
            return str(row["role"]) if row else "ASSOCIATE"

    async def _record_failure(
        self,
        *,
        firm_id: str,
        uploaded_by: str,
        version_id: str,
        event_id: str,
        error: str,
        latency_ms: float,
    ) -> None:
        try:
            role = await self._lookup_lawyer_role(uploaded_by)
            async with self._db.rls_transaction(firm_id, uploaded_by, role) as conn:
                await conn.execute(
                    "UPDATE document_versions SET index_status = 'FAILED' WHERE version_id = %s",
                    (version_id,),
                )
                if event_id:
                    await conn.execute(
                        """
                        UPDATE outbox_events
                        SET retry_count = retry_count + 1,
                            status = CASE WHEN retry_count + 1 >= 5 THEN 'DEAD' ELSE status END
                        WHERE event_id = %s
                        """,
                        (event_id,),
                    )
                await write_audit_log(
                    conn,
                    firm_id=firm_id,
                    lawyer_id=uploaded_by,
                    event_category="OUTBOX_INGEST",
                    sql_or_action="INGEST_DOC_VERSION_FAILED",
                    latency_ms=latency_ms,
                    detail={"event_id": event_id, "version_id": version_id, "error": error[:400]},
                )
        except Exception as inner_exc:
            logger.error("Failed recording ingestion error state: %s", inner_exc)

    async def run_forever(self, stop_event: asyncio.Event) -> None:
        """持续运行的后台消费循环，适用于 FastAPI lifespan 托管或独立 Worker 命令行启动。"""
        await self.ensure_consumer_group()
        logger.info(
            "DocumentIngestWorker listening on stream=%s group=%s consumer=%s",
            self._settings.outbox_stream_key,
            self._settings.outbox_consumer_group,
            self._settings.outbox_consumer_name,
        )
        while not stop_event.is_set():
            try:
                await self.poll_once(count=10, block_ms=self._settings.worker_block_ms)
            except asyncio.CancelledError:
                break
            except Exception as exc:
                logger.warning("Worker poll tick error: %s", exc)
                await asyncio.sleep(1.0)


async def _run_cli() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = get_settings()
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
    worker = DocumentIngestWorker(settings=settings, db=db, redis=redis, embedder=embedder)
    stop_event = asyncio.Event()
    try:
        await worker.run_forever(stop_event)
    finally:
        await redis.aclose()
        await db.close()


if __name__ == "__main__":
    asyncio.run(_run_cli())
