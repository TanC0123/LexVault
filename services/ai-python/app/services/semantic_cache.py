"""Redis two-tier semantic cache (exact normalized hash + cosine >= 0.94 vector neighbor).

Security boundary:
- Pure public statute queries (`case_id is None`) share scope by `(as_of_date, include_statutes)`.
- Case-scoped queries are strictly partitioned by `(firm_id, lawyer_id, case_id, as_of_date)`
  so Redis cache can NEVER bypass PostgreSQL RLS Chinese Wall isolation.
"""

from __future__ import annotations

import base64
import hashlib
import json
import logging
import re
from datetime import date
from typing import Any, Optional
from uuid import UUID

import numpy as np
from redis.asyncio import Redis

from app.config import Settings

logger = logging.getLogger("lexvault.semantic_cache")

_NORM_RE = re.compile(r"[\s\.,;:!?，。；：！？、（）()【】\[\]《》\"'“”‘’]+")
_KEY_PREFIX = "lexvault:rag_cache"


def normalize_query_text(query: str) -> str:
    return _NORM_RE.sub("", query.strip().lower())


def _encode_vec(vec: list[float]) -> str:
    arr = np.asarray(vec, dtype=np.float32)
    norm = float(np.linalg.norm(arr))
    if norm > 0:
        arr = arr / norm
    return base64.b64encode(arr.tobytes()).decode("ascii")


def _decode_vec(b64: str) -> np.ndarray:
    raw = base64.b64decode(b64.encode("ascii"))
    return np.frombuffer(raw, dtype=np.float32)


class SemanticCacheService:
    def __init__(self, redis: Redis, settings: Settings) -> None:
        self._redis = redis
        self._ttl = settings.semantic_cache_ttl_seconds
        self._threshold = settings.semantic_cache_threshold
        self._max_recent = settings.semantic_cache_max_recent

    def _scope_key(
        self,
        *,
        firm_id: UUID,
        lawyer_id: UUID,
        case_id: Optional[UUID],
        as_of_date: date,
        include_statutes: bool,
    ) -> str:
        if case_id is None:
            return f"pub:{as_of_date.isoformat()}:{int(include_statutes)}"
        return f"case:{firm_id}:{lawyer_id}:{case_id}:{as_of_date.isoformat()}:{int(include_statutes)}"

    async def lookup(
        self,
        *,
        firm_id: UUID,
        lawyer_id: UUID,
        case_id: Optional[UUID],
        as_of_date: date,
        include_statutes: bool,
        query: str,
        query_vec: list[float],
    ) -> tuple[Optional[dict[str, Any]], str]:
        """Returns `(cached_payload, cache_mode)` where mode is EXACT_HIT / SEMANTIC_HIT / MISS."""
        scope = self._scope_key(
            firm_id=firm_id,
            lawyer_id=lawyer_id,
            case_id=case_id,
            as_of_date=as_of_date,
            include_statutes=include_statutes,
        )
        norm_q = normalize_query_text(query)
        q_hash = hashlib.sha256(norm_q.encode("utf-8")).hexdigest()[:24]
        exact_key = f"{_KEY_PREFIX}:exact:{scope}:{q_hash}"

        try:
            raw_exact = await self._redis.get(exact_key)
            if raw_exact:
                return (json.loads(raw_exact), "EXACT_HIT")

            vec_list_key = f"{_KEY_PREFIX}:vec:{scope}"
            recent_items = await self._redis.lrange(vec_list_key, 0, self._max_recent - 1)
            if not recent_items:
                return (None, "MISS")

            q_arr = np.asarray(query_vec, dtype=np.float32)
            q_norm = float(np.linalg.norm(q_arr))
            if q_norm > 0:
                q_arr = q_arr / q_norm

            best_sim = -1.0
            best_payload: Optional[dict[str, Any]] = None
            for raw_item in recent_items:
                try:
                    entry = json.loads(raw_item)
                    cand_vec = _decode_vec(entry["vec_b64"])
                    if cand_vec.shape != q_arr.shape:
                        continue
                    sim = float(np.dot(q_arr, cand_vec))
                    if sim > best_sim:
                        best_sim = sim
                        best_payload = entry["payload"]
                except Exception:
                    continue

            if best_payload is not None and best_sim >= self._threshold:
                return (best_payload, f"SEMANTIC_HIT(sim={best_sim:.3f})")
            return (None, "MISS")
        except Exception as exc:
            logger.warning("Semantic cache lookup skipped due to Redis error: %s", exc)
            return (None, "MISS")

    async def store(
        self,
        *,
        firm_id: UUID,
        lawyer_id: UUID,
        case_id: Optional[UUID],
        as_of_date: date,
        include_statutes: bool,
        query: str,
        query_vec: list[float],
        payload: dict[str, Any],
    ) -> None:
        scope = self._scope_key(
            firm_id=firm_id,
            lawyer_id=lawyer_id,
            case_id=case_id,
            as_of_date=as_of_date,
            include_statutes=include_statutes,
        )
        norm_q = normalize_query_text(query)
        q_hash = hashlib.sha256(norm_q.encode("utf-8")).hexdigest()[:24]
        exact_key = f"{_KEY_PREFIX}:exact:{scope}:{q_hash}"
        vec_list_key = f"{_KEY_PREFIX}:vec:{scope}"

        try:
            serialized_payload = json.dumps(payload, ensure_ascii=False)
            vec_entry = json.dumps(
                {
                    "query": query,
                    "vec_b64": _encode_vec(query_vec),
                    "payload": payload,
                },
                ensure_ascii=False,
            )
            pipe = self._redis.pipeline()
            pipe.setex(exact_key, self._ttl, serialized_payload)
            pipe.lpush(vec_list_key, vec_entry)
            pipe.ltrim(vec_list_key, 0, self._max_recent - 1)
            pipe.expire(vec_list_key, self._ttl)
            await pipe.execute()
        except Exception as exc:
            logger.warning("Semantic cache store skipped due to Redis error: %s", exc)

    async def clear_all(self) -> int:
        deleted = 0
        cursor = 0
        while True:
            cursor, keys = await self._redis.scan(cursor=cursor, match=f"{_KEY_PREFIX}:*", count=200)
            if keys:
                deleted += await self._redis.delete(*keys)
            if cursor == 0:
                break
        return deleted
