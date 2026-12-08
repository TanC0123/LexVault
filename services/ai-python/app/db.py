"""PostgreSQL 17 async connection pool (`lexvault_app`) with strict transaction-scoped `SET LOCAL` RLS."""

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
    """Manages psycopg3 AsyncConnectionPool strictly as `lexvault_app` (NOBYPASSRLS)."""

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
        # Defense-in-depth runtime verification: refuse to operate with SUPERUSER/BYPASSRLS!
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
        """Acquire a pooled connection, open a transaction, and inject `SET LOCAL` RLS GUCs.

        Because `is_local=true`, PostgreSQL automatically clears `app.current_*` at
        COMMIT/ROLLBACK — eliminating connection-pool cross-tenant / cross-lawyer leakage.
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
        """Transaction with NO RLS context (Fail-Closed on RLS tables; used for non-RLS `outbox_events`)."""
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
    """Append a row to the monthly-partitioned `audit_trace_logs` table (INSERT-only)."""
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
    """Serialize a 1024-dim float vector to pgvector literal `[v1,v2,...]`."""
    return "[" + ",".join(f"{v:.6f}" for v in vec) + "]"
