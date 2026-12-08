"""Engine X-Ray observability context & Base64 X-Engine-Trace HTTP header middleware.

Format is 100% aligned with Java core-java `EngineTraceResponseAdvice` so the
Sprint 4 frontend Engine X-Ray drawer consumes both services without adaptation.
"""

from __future__ import annotations

import base64
import json
import time
from contextvars import ContextVar
from dataclasses import dataclass, field
from typing import Any, Optional

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

HEADER_NAME = "X-Engine-Trace"


@dataclass
class TraceState:
    start_perf: float = field(default_factory=time.perf_counter)
    rls_context: Optional[dict[str, Any]] = None
    sql_or_proc: Optional[str] = None
    index_path: Optional[str] = None
    cache: Optional[str] = None
    rows_returned: Optional[int] = None
    extra: dict[str, Any] = field(default_factory=dict)


_TRACE_VAR: ContextVar[Optional[TraceState]] = ContextVar("lexvault_engine_trace", default=None)


def start_trace() -> TraceState:
    state = TraceState()
    _TRACE_VAR.set(state)
    return state


def get_trace_state() -> TraceState:
    state = _TRACE_VAR.get()
    if state is None:
        state = start_trace()
    return state


def set_rls_context(firm_id: Optional[str], lawyer_id: Optional[str], role: Optional[str]) -> None:
    state = get_trace_state()
    state.rls_context = {
        "firm_id": firm_id,
        "lawyer_id": lawyer_id,
        "role": role,
        "scope": "SET LOCAL (tx-bound)",
    }


def record_trace(
    sql_or_proc: Optional[str] = None,
    index_path: Optional[str] = None,
    rows_returned: Optional[int] = None,
    cache: Optional[str] = None,
    **extra: Any,
) -> None:
    state = get_trace_state()
    if sql_or_proc is not None:
        state.sql_or_proc = sql_or_proc
    if index_path is not None:
        state.index_path = index_path
    if rows_returned is not None:
        state.rows_returned = rows_returned
    if cache is not None:
        state.cache = cache
    if extra:
        state.extra.update(extra)


def snapshot_trace() -> dict[str, Any]:
    state = _TRACE_VAR.get()
    if state is None:
        return {
            "service": "ai-python",
            "rls_context": {"scope": "NONE (Fail-Closed)"},
            "sql_or_proc": "N/A",
            "index_path": "FastAPI AI Engine",
            "cache": "N/A",
            "latency_ms": 0.0,
        }
    latency_ms = round((time.perf_counter() - state.start_perf) * 1000.0, 2)
    payload: dict[str, Any] = {
        "service": "ai-python",
        "rls_context": state.rls_context or {"scope": "NONE (Fail-Closed)"},
        "sql_or_proc": state.sql_or_proc or "N/A",
        "index_path": state.index_path or "PostgreSQL 17 pgvector HNSW / RLS",
        "cache": state.cache or "PG Direct",
        "latency_ms": latency_ms,
    }
    if state.rows_returned is not None:
        payload["rows_returned"] = state.rows_returned
    if state.extra:
        payload.update(state.extra)
    return payload


def encode_trace_header(payload: dict[str, Any]) -> str:
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    return base64.b64encode(raw).decode("ascii")


class EngineTraceMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next) -> Response:
        token = _TRACE_VAR.set(TraceState())
        try:
            response = await call_next(request)
            if HEADER_NAME not in response.headers:
                response.headers[HEADER_NAME] = encode_trace_header(snapshot_trace())
            return response
        finally:
            _TRACE_VAR.reset(token)
