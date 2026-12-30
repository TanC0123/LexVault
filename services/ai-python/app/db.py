"""基于 `lexvault_app` 账号与严格事务级 `SET LOCAL` RLS 的 PostgreSQL 17 异步连接池管理。"""

from __future__ import annotations

import json
import logging
from contextlib import asynccontextmanager
from typing import Any, AsyncIterator, Optional
from uuid import UUID

import psycopg
from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from app.config import Settings
from app.security import AuthenticatedLawyer

logger = logging.getLogger("lexvault.db")


class DatabaseManager:
    """严格以 `lexvault_app`（NOBYPASSRLS）身份管理 psycopg3 异步连接池 AsyncConnectionPool。"""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self.pool: Optional[AsyncConnectionPool] = None

    async def open(self) -> None:
        if self.pool is not None:
            return
        self.pool = AsyncConnectionPool(
            conninfo=self._settings.pg_conninfo,
            min_size=self._settings.pg_pool_min_size,
            max_size=self._settings.pg_pool_max_size,
            open=False,
            kwargs={"row_factory": dict_row},
        )
        await self.pool.open(wait=True)
        # 纵深防御运行时校验：严禁以 SUPERUSER 或 BYPASSRLS 特权角色启动服务！
        async with self.pool.connection() as conn:
            async with conn.cursor() as cur:
                await cur.execute(
                    "SELECT current_user, rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user"
                )
                row = await cur.fetchone()
                if row and (row["rolsuper"] or row["rolbypassrls"]):
                    await self.close()
                    raise RuntimeError(
                        f"RLS SECURITY VIOLATION: ai-python must NOT connect as privileged role {row['current_user']}"
                    )
        logger.info(
            "PostgreSQL pool ready (user=%s, min=%d, max=%d)",
            self._settings.postgres_app_user,
            self._settings.pg_pool_min_size,
            self._settings.pg_pool_max_size,
        )

    async def close(self) -> None:
        if self.pool is not None:
            await self.pool.close()
            self.pool = None

    @asynccontextmanager
    async def rls_transaction(
        self,
        firm_id: UUID | str,
        lawyer_id: UUID | str,
        role: str,
    ) -> AsyncIterator[psycopg.AsyncConnection]:
        """从连接池获取连接、开启事务，并注入事务级 `SET LOCAL` RLS 会话变量（GUC）。

        由于指定了 `is_local=true`，PostgreSQL 会在 COMMIT/ROLLBACK 时自动清空 `app.current_*`，
        彻底杜绝连接池复用导致的跨租户或跨律师数据串话泄漏。
        """
        if self.pool is None:
            raise RuntimeError("DatabaseManager pool is not initialized")
        async with self.pool.connection() as conn:
            async with conn.transaction():
                await conn.execute(
                    """
                    SELECT set_config('app.current_firm_id', %s, true),
                           set_config('app.current_lawyer_id', %s, true),
                           set_config('app.current_role', %s, true)
                    """,
                    (str(firm_id), str(lawyer_id), role),
                )
                yield conn

    @asynccontextmanager
    async def lawyer_transaction(
        self, lawyer: AuthenticatedLawyer
    ) -> AsyncIterator[psycopg.AsyncConnection]:
        async with self.rls_transaction(lawyer.firm_id, lawyer.lawyer_id, lawyer.role) as conn:
            yield conn

    @asynccontextmanager
    async def plain_transaction(self) -> AsyncIterator[psycopg.AsyncConnection]:
        """不注入 RLS 上下文的普通事务（访问受 RLS 保护的表时将触发 Fail-Closed 拒绝；用于非 RLS 表如 `outbox_events`）。"""
        if self.pool is None:
            raise RuntimeError("DatabaseManager pool is not initialized")
        async with self.pool.connection() as conn:
            async with conn.transaction():
                yield conn


async def write_audit_log(
    conn: psycopg.AsyncConnection,
    *,
    firm_id: UUID | str,
    lawyer_id: Optional[UUID | str],
    event_category: str,
    sql_or_action: str,
    latency_ms: float,
    token_in: int = 0,
    token_out: int = 0,
    cache_hit: bool = False,
    detail: Optional[dict[str, Any]] = None,
) -> None:
    """向按月分区的 `audit_trace_logs` 表追加一条审计记录（仅允许 INSERT 追加写）。"""
    await conn.execute(
        """
        INSERT INTO audit_trace_logs (
            firm_id, lawyer_id, event_category, sql_or_action,
            latency_ms, token_in, token_out, cache_hit, detail_json
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s::jsonb)
        """,
        (
            str(firm_id),
            str(lawyer_id) if lawyer_id is not None else None,
            event_category,
            sql_or_action[:160],
            round(float(latency_ms), 2),
            int(token_in),
            int(token_out),
            bool(cache_hit),
            json.dumps(detail or {}, ensure_ascii=False),
        ),
    )


def format_pgvector(vec: list[float]) -> str:
    """将 1024 维浮点向量序列化为 pgvector 字面量格式 `[v1,v2,...]`。"""
    return "[" + ",".join(f"{v:.6f}" for v in vec) + "]"
