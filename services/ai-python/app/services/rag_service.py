"""时态混合法律 RAG 服务：PostgreSQL `hybrid_legal_search` + 领域重排序 + 引文护栏 + SSE 流式推送。"""

from __future__ import annotations

import asyncio
import json
import logging
import re
import time
from datetime import date
from typing import Any, AsyncIterator, Optional
from uuid import UUID

import numpy as np

from app.db import DatabaseManager, format_pgvector, write_audit_log
from app.providers.embedding import EmbeddingProvider
from app.providers.llm import LLMClient
from app.providers.tokenizer import extract_article_aliases, segment_for_query
from app.schemas import (
    CitationItem,
    RagChatRequest,
    RagChatResponse,
    RagSearchRequest,
    RagSearchResponse,
)
from app.security import AuthenticatedLawyer
from app.services.semantic_cache import SemanticCacheService
from app.xray import record_trace, snapshot_trace

logger = logging.getLogger("lexvault.rag")

# 匹配方括号形式的引文角标，例如 [卷宗 P.3 §2] 或 [中华人民共和国公司法(2023修订版) 第四十七条]
_CITATION_BRACKET_RE = re.compile(r"\[([^\[\]\n]{2,80})\]")
_CITATION_HINT_RE = re.compile(r"(?:卷宗|法条|民法典|公司法|劳动合同法|民事诉讼法|中华人民共和国|P\.\d+)")


def verify_and_guard_citations(
    answer: str, candidates: list[CitationItem]
) -> tuple[str, list[str], list[str]]:
    """后端引文防幻觉护栏（风险 R06 防护）：
    确保回答中每一个 `[citation]` 方括号引文角标都严格对应本次真实检索命中的候选证据；
    任何模型捏造的引文标签都会被剔除并记录至 `stripped_labels`。
    """
    valid_map = {c.citation_label: c for c in candidates}
    verified: list[str] = []
    stripped: list[str] = []

    def _replace(match: re.Match[str]) -> str:
        label = match.group(1).strip()
        if label in valid_map:
            if label not in verified:
                verified.append(label)
            return f"[{label}]"
        if _CITATION_HINT_RE.search(label):
            if label not in stripped:
                stripped.append(label)
            return ""
        # 非引文类方括号文本（例如 [重要提示]）保持原样保留
        return match.group(0)

    guarded = _CITATION_BRACKET_RE.sub(_replace, answer)
    # 清理剔除幻觉引文后可能残留的连续多余空格
    guarded = re.sub(r"[ \t]{2,}", " ", guarded)
    return guarded, verified, stripped


class LegalRagService:
    def __init__(
        self,
        *,
        db: DatabaseManager,
        embedder: EmbeddingProvider,
        llm: LLMClient,
        cache: SemanticCacheService,
    ) -> None:
        self._db = db
        self._embedder = embedder
        self._llm = llm
        self._cache = cache

    async def search(
        self, lawyer: AuthenticatedLawyer, req: RagSearchRequest
    ) -> tuple[RagSearchResponse, Optional[str]]:
        """在 `SET LOCAL` RLS 约束下执行单 SQL 时态混合检索，并按需叠加领域重排序（Rerank）。"""
        t0 = time.perf_counter()
        segmented = segment_for_query(req.query)
        query_vec = await asyncio.to_thread(self._embedder.embed_query, req.query)
        vec_lit = format_pgvector(query_vec)

        rls_blocked_notice: Optional[str] = None
        fetch_k = min(20, max(req.top_k * 2, 10))

        async with self._db.lawyer_transaction(lawyer) as conn:
            # 1. 若指定了目标 case_id，先在 FORCE RLS 策略下校验当前律师可见性
            if req.case_id is not None:
                cur_case = await conn.execute(
                    "SELECT case_id, title, is_confidential FROM cases WHERE case_id = %s",
                    (str(req.case_id),),
                )
                case_row = await cur_case.fetchone()
                if case_row is None:
                    rls_blocked_notice = (
                        f"目标案件 {req.case_id} 对当前账号 {lawyer.full_name}({lawyer.role}) 不可见或被 PostgreSQL RLS 保密墙拦截。"
                    )
                    await write_audit_log(
                        conn,
                        firm_id=lawyer.firm_id,
                        lawyer_id=lawyer.lawyer_id,
                        event_category="SECURITY_RLS_BLOCK",
                        sql_or_action="hybrid_legal_search(RLS_TARGET_CASE_BLOCKED)",
                        latency_ms=round((time.perf_counter() - t0) * 1000.0, 2),
                        detail={
                            "target_case_id": str(req.case_id),
                            "query_preview": req.query[:120],
                            "lawyer_role": lawyer.role,
                        },
                    )

            # 2. 执行单 SQL 时态混合法律检索函数（SECURITY INVOKER，自动强制执行 RLS 隔离！）
            cur = await conn.execute(
                """
                SELECT source_type, source_id, citation_label, content,
                       rrf_score, fts_rank, vec_rank
                FROM hybrid_legal_search(%s, %s, %s::vector, %s, %s, %s)
                """,
                (
                    str(req.case_id) if req.case_id is not None else None,
                    segmented,
                    vec_lit,
                    req.as_of_date,
                    fetch_k,
                    req.include_statutes,
                ),
            )
            raw_rows = await cur.fetchall()

            # 3. 补全结构化定位元数据（页码 page_no、段落号 para_index、文档 ID 与法条版本信息）
            chunk_ids = [str(r["source_id"]) for r in raw_rows if r["source_type"] == "CASE_DOC"]
            statute_ids = [str(r["source_id"]) for r in raw_rows if r["source_type"] == "STATUTE"]

            chunk_meta: dict[str, dict[str, Any]] = {}
            if chunk_ids:
                c_cur = await conn.execute(
                    """
                    SELECT chunk_id::text AS id, doc_id, version_id, page_no, para_index
                    FROM document_chunks
                    WHERE chunk_id = ANY(%s::uuid[])
                    """,
                    (chunk_ids,),
                )
                for row in await c_cur.fetchall():
                    chunk_meta[row["id"]] = row

            statute_meta: dict[str, dict[str, Any]] = {}
            if statute_ids:
                s_cur = await conn.execute(
                    """
                    SELECT sv.statute_ver_id::text AS id, s.law_name, sv.version_tag, sv.article_no
                    FROM statute_versions sv
                    JOIN statutes s ON s.statute_id = sv.statute_id
                    WHERE sv.statute_ver_id = ANY(%s::uuid[])
                    """,
                    (statute_ids,),
                )
                for row in await s_cur.fetchall():
                    statute_meta[row["id"]] = row

        items: list[CitationItem] = []
        for r in raw_rows:
            sid = str(r["source_id"])
            cm = chunk_meta.get(sid, {})
            sm = statute_meta.get(sid, {})
            rrf = float(r["rrf_score"])
            items.append(
                CitationItem(
                    source_type=r["source_type"],
                    source_id=r["source_id"],
                    citation_label=r["citation_label"],
                    content=r["content"],
                    rrf_score=round(rrf, 6),
                    rerank_score=round(rrf, 6),
                    fts_rank=r["fts_rank"],
                    vec_rank=r["vec_rank"],
                    doc_id=cm.get("doc_id"),
                    version_id=cm.get("version_id"),
                    page_no=cm.get("page_no"),
                    para_index=cm.get("para_index"),
                    law_name=sm.get("law_name"),
                    version_tag=sm.get("version_tag"),
                    article_no=sm.get("article_no"),
                )
            )

        if req.rerank and items:
            items = await asyncio.to_thread(
                self._rerank_candidates, req.query, segmented, query_vec, items, req.case_id is not None
            )

        top_items = items[: req.top_k]
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        record_trace(
            sql_or_proc=(
                f"SELECT * FROM hybrid_legal_search(case={req.case_id or 'ALL_AUTH'}, "
                f"as_of={req.as_of_date.isoformat()}, top_k={req.top_k})"
            ),
            index_path=(
                "HNSW(iterative_scan=strict_order) + GIN(segmented_tsv) + GiST(effective_period) + RRF"
                + (" + Rerank" if req.rerank else "")
            ),
            rows_returned=len(top_items),
            cache=f"PG Direct ({latency_ms}ms)",
            embedding_provider=self._embedder.provider_name,
        )

        return (
            RagSearchResponse(
                query=req.query,
                segmented_query=segmented,
                case_id=req.case_id,
                as_of_date=req.as_of_date,
                embedding_provider=self._embedder.provider_name,
                hits=top_items,
                latency_ms=latency_ms,
            ),
            rls_blocked_notice,
        )

    def _rerank_candidates(
        self,
        query: str,
        segmented_query: str,
        query_vec: list[float],
        candidates: list[CitationItem],
        has_case_scope: bool,
    ) -> list[CitationItem]:
        """领域感知重排序器：融合 PostgreSQL RRF 分数、语义余弦相似度以及精确法条编号/法律术语信号。"""
        q_arr = np.asarray(query_vec, dtype=np.float32)
        q_norm = float(np.linalg.norm(q_arr))
        if q_norm > 0:
            q_arr = q_arr / q_norm

        article_aliases = extract_article_aliases(query)
        q_terms = [t for t in segmented_query.split() if len(t) >= 2]
        cand_vecs = self._embedder.embed_texts(
            [f"{c.citation_label} {c.content}" for c in candidates]
        )

        reranked: list[CitationItem] = []
        for cand, c_vec in zip(candidates, cand_vecs):
            c_arr = np.asarray(c_vec, dtype=np.float32)
            c_norm = float(np.linalg.norm(c_arr))
            if c_norm > 0:
                c_arr = c_arr / c_norm
            cos_sim = max(0.0, float(np.dot(q_arr, c_arr)))

            full_text = f"{cand.citation_label} {cand.content}"
            article_bonus = 0.0
            if article_aliases and any(a in full_text for a in article_aliases):
                article_bonus = 0.35

            law_bonus = 0.0
            for law_kw in ("公司法", "民法典", "劳动合同法", "民事诉讼法"):
                if law_kw in query and law_kw in full_text:
                    law_bonus = 0.15
                    break

            term_hits = sum(1 for t in q_terms if t in full_text)
            term_ratio = (term_hits / len(q_terms)) if q_terms else 0.0

            dual_signal_bonus = 0.10 if (cand.fts_rank is not None and cand.vec_rank is not None) else 0.0
            case_bonus = 0.06 if (has_case_scope and cand.source_type == "CASE_DOC") else 0.0

            # 将 RRF 分数（典型上限约 0.0328）缩放到 [0, 1] 区间，与余弦相似度及词法特征联合加权
            normalized_rrf = min(1.0, cand.rrf_score / 0.033)
            score = (
                0.26 * normalized_rrf
                + 0.52 * cos_sim
                + 0.16 * term_ratio
                + article_bonus
                + law_bonus
                + dual_signal_bonus
                + case_bonus
            )
            reranked.append(cand.model_copy(update={"rerank_score": round(score, 6)}))

        reranked.sort(key=lambda c: (c.rerank_score, c.rrf_score), reverse=True)
        return reranked

    async def chat(
        self, lawyer: AuthenticatedLawyer, req: RagChatRequest
    ) -> RagChatResponse:
        """同步法律 RAG 问答：集成 Redis 语义缓存、后端引文护栏与审计轨迹落库。"""
        t0 = time.perf_counter()
        query_vec = await asyncio.to_thread(self._embedder.embed_query, req.query)

        # 1. 查询 Redis 语义缓存（严格按租户/律师/案件/适用基准日维度隔离！）
        if req.use_cache:
            cached, cache_mode = await self._cache.lookup(
                firm_id=lawyer.firm_id,
                lawyer_id=lawyer.lawyer_id,
                case_id=req.case_id,
                as_of_date=req.as_of_date,
                include_statutes=req.include_statutes,
                query=req.query,
                query_vec=query_vec,
            )
            if cached is not None:
                latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                cached_resp = RagChatResponse.model_validate(
                    {
                        **cached,
                        "query": req.query,
                        "cache_hit": True,
                        "cache_mode": cache_mode,
                        "token_in": 0,
                        "token_out": 0,
                        "latency_ms": latency_ms,
                    }
                )
                await self._write_rag_audit(
                    lawyer=lawyer,
                    req=req,
                    action=f"redis_semantic_cache:{cache_mode}",
                    latency_ms=latency_ms,
                    token_in=0,
                    token_out=0,
                    cache_hit=True,
                    hits_count=len(cached_resp.citations),
                    llm_provider=cached_resp.llm_provider,
                )
                record_trace(
                    sql_or_proc="Redis Semantic Cache Short-Circuit (Zero PG/LLM Cost)",
                    index_path=f"Redis {cache_mode} (cos>=0.94, scope-isolated)",
                    rows_returned=len(cached_resp.citations),
                    cache=f"{cache_mode} ({latency_ms}ms)",
                )
                return cached_resp

        # 2. 在 FORCE RLS 保护下执行时态混合检索
        search_res, rls_blocked_notice = await self.search(
            lawyer,
            RagSearchRequest(
                query=req.query,
                case_id=req.case_id,
                as_of_date=req.as_of_date,
                top_k=req.top_k,
                include_statutes=req.include_statutes,
                rerank=True,
            ),
        )

        # 3. 有据可查的 LLM 回答生成 + 后端引文护栏核验
        gen = await self._llm.complete_rag_answer(
            query=req.query,
            as_of_date=req.as_of_date,
            citations=search_res.hits,
            rls_blocked_notice=rls_blocked_notice,
        )
        guarded_answer, verified_labels, stripped_labels = verify_and_guard_citations(
            gen.text, search_res.hits
        )

        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        response = RagChatResponse(
            query=req.query,
            case_id=req.case_id,
            as_of_date=req.as_of_date,
            answer=guarded_answer,
            citations=search_res.hits,
            verified_citation_labels=verified_labels,
            stripped_hallucinated_labels=stripped_labels,
            cache_hit=False,
            cache_mode="MISS",
            llm_provider=gen.provider,
            embedding_provider=self._embedder.provider_name,
            token_in=gen.token_in,
            token_out=gen.token_out,
            latency_ms=latency_ms,
            rls_blocked_notice=rls_blocked_notice,
        )

        # 4. 仅在安全前提下写入 Redis 语义缓存（未被 RLS 拦截且检索命中结果非空）
        if req.use_cache and rls_blocked_notice is None and search_res.hits:
            await self._cache.store(
                firm_id=lawyer.firm_id,
                lawyer_id=lawyer.lawyer_id,
                case_id=req.case_id,
                as_of_date=req.as_of_date,
                include_statutes=req.include_statutes,
                query=req.query,
                query_vec=query_vec,
                payload=response.model_dump(mode="json"),
            )

        await self._write_rag_audit(
            lawyer=lawyer,
            req=req,
            action="hybrid_legal_search+rag_chat",
            latency_ms=latency_ms,
            token_in=gen.token_in,
            token_out=gen.token_out,
            cache_hit=False,
            hits_count=len(search_res.hits),
            llm_provider=gen.provider,
        )
        record_trace(
            sql_or_proc=(
                f"SELECT * FROM hybrid_legal_search(case={req.case_id or 'ALL_AUTH'}, "
                f"as_of={req.as_of_date.isoformat()}) -> LLM({gen.provider})"
            ),
            index_path="HNSW(iterative_scan=strict_order) + GIN(tsvector) + GiST(daterange) + RRF + Rerank",
            rows_returned=len(search_res.hits),
            cache=f"MISS -> PG {search_res.latency_ms}ms / Total {latency_ms}ms",
            token_in=gen.token_in,
            token_out=gen.token_out,
        )
        return response

    async def stream_chat_sse(
        self, lawyer: AuthenticatedLawyer, req: RagChatRequest
    ) -> AsyncIterator[str]:
        """SSE 事件流接口：依次推送 `citations`、`delta`、`done` 与 `trace` 事件。"""
        t0 = time.perf_counter()
        query_vec = await asyncio.to_thread(self._embedder.embed_query, req.query)

        # 1. 语义缓存快速路径命中短路
        if req.use_cache:
            cached, cache_mode = await self._cache.lookup(
                firm_id=lawyer.firm_id,
                lawyer_id=lawyer.lawyer_id,
                case_id=req.case_id,
                as_of_date=req.as_of_date,
                include_statutes=req.include_statutes,
                query=req.query,
                query_vec=query_vec,
            )
            if cached is not None:
                latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                citations = cached.get("citations", [])
                answer = cached.get("answer", "")
                yield _sse_event("citations", {"citations": citations, "cache_hit": True, "cache_mode": cache_mode})
                yield _sse_event("delta", {"content": answer})
                await self._write_rag_audit(
                    lawyer=lawyer,
                    req=req,
                    action=f"redis_semantic_cache_sse:{cache_mode}",
                    latency_ms=latency_ms,
                    token_in=0,
                    token_out=0,
                    cache_hit=True,
                    hits_count=len(citations),
                    llm_provider=cached.get("llm_provider", "cache"),
                )
                record_trace(
                    sql_or_proc="Redis Semantic Cache Short-Circuit (SSE)",
                    index_path=f"Redis {cache_mode} (cos>=0.94)",
                    rows_returned=len(citations),
                    cache=f"{cache_mode} ({latency_ms}ms)",
                )
                yield _sse_event(
                    "done",
                    {
                        "answer": answer,
                        "verified_citation_labels": cached.get("verified_citation_labels", []),
                        "stripped_hallucinated_labels": [],
                        "cache_hit": True,
                        "cache_mode": cache_mode,
                        "token_in": 0,
                        "token_out": 0,
                        "latency_ms": latency_ms,
                    },
                )
                yield _sse_event("trace", snapshot_trace())
                return

        # 2. 在 FORCE RLS 保护下执行时态混合检索
        search_res, rls_blocked_notice = await self.search(
            lawyer,
            RagSearchRequest(
                query=req.query,
                case_id=req.case_id,
                as_of_date=req.as_of_date,
                top_k=req.top_k,
                include_statutes=req.include_statutes,
                rerank=True,
            ),
        )
        yield _sse_event(
            "citations",
            {
                "citations": [c.model_dump(mode="json") for c in search_res.hits],
                "cache_hit": False,
                "cache_mode": "MISS",
                "rls_blocked_notice": rls_blocked_notice,
            },
        )

        # 3. 从 LLM 提供方流式推送增量内容片段
        final_gen = None
        async for delta, gen_result in self._llm.stream_rag_answer(
            query=req.query,
            as_of_date=req.as_of_date,
            citations=search_res.hits,
            rls_blocked_notice=rls_blocked_notice,
        ):
            if delta:
                yield _sse_event("delta", {"content": delta})
            if gen_result is not None:
                final_gen = gen_result

        assert final_gen is not None
        guarded_answer, verified_labels, stripped_labels = verify_and_guard_citations(
            final_gen.text, search_res.hits
        )
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)

        final_obj = RagChatResponse(
            query=req.query,
            case_id=req.case_id,
            as_of_date=req.as_of_date,
            answer=guarded_answer,
            citations=search_res.hits,
            verified_citation_labels=verified_labels,
            stripped_hallucinated_labels=stripped_labels,
            cache_hit=False,
            cache_mode="MISS",
            llm_provider=final_gen.provider,
            embedding_provider=self._embedder.provider_name,
            token_in=final_gen.token_in,
            token_out=final_gen.token_out,
            latency_ms=latency_ms,
            rls_blocked_notice=rls_blocked_notice,
        )

        if req.use_cache and rls_blocked_notice is None and search_res.hits:
            await self._cache.store(
                firm_id=lawyer.firm_id,
                lawyer_id=lawyer.lawyer_id,
                case_id=req.case_id,
                as_of_date=req.as_of_date,
                include_statutes=req.include_statutes,
                query=req.query,
                query_vec=query_vec,
                payload=final_obj.model_dump(mode="json"),
            )

        await self._write_rag_audit(
            lawyer=lawyer,
            req=req,
            action="hybrid_legal_search+rag_stream",
            latency_ms=latency_ms,
            token_in=final_gen.token_in,
            token_out=final_gen.token_out,
            cache_hit=False,
            hits_count=len(search_res.hits),
            llm_provider=final_gen.provider,
        )
        record_trace(
            sql_or_proc=(
                f"SELECT * FROM hybrid_legal_search(case={req.case_id or 'ALL_AUTH'}, "
                f"as_of={req.as_of_date.isoformat()}) -> SSE({final_gen.provider})"
            ),
            index_path="HNSW(iterative_scan=strict_order) + GIN(tsvector) + GiST(daterange) + RRF + Rerank",
            rows_returned=len(search_res.hits),
            cache=f"MISS -> PG {search_res.latency_ms}ms / Total {latency_ms}ms",
            token_in=final_gen.token_in,
            token_out=final_gen.token_out,
        )

        yield _sse_event(
            "done",
            {
                "answer": guarded_answer,
                "verified_citation_labels": verified_labels,
                "stripped_hallucinated_labels": stripped_labels,
                "cache_hit": False,
                "cache_mode": "MISS",
                "llm_provider": final_gen.provider,
                "token_in": final_gen.token_in,
                "token_out": final_gen.token_out,
                "latency_ms": latency_ms,
                "rls_blocked_notice": rls_blocked_notice,
            },
        )
        yield _sse_event("trace", snapshot_trace())

    async def _write_rag_audit(
        self,
        *,
        lawyer: AuthenticatedLawyer,
        req: RagChatRequest,
        action: str,
        latency_ms: float,
        token_in: int,
        token_out: int,
        cache_hit: bool,
        hits_count: int,
        llm_provider: str,
    ) -> None:
        try:
            async with self._db.lawyer_transaction(lawyer) as conn:
                await write_audit_log(
                    conn,
                    firm_id=lawyer.firm_id,
                    lawyer_id=lawyer.lawyer_id,
                    event_category="AI_RAG_TRACE",
                    sql_or_action=action,
                    latency_ms=latency_ms,
                    token_in=token_in,
                    token_out=token_out,
                    cache_hit=cache_hit,
                    detail={
                        "case_id": str(req.case_id) if req.case_id else None,
                        "as_of_date": req.as_of_date.isoformat(),
                        "hits_count": hits_count,
                        "llm_provider": llm_provider,
                        "embedding_provider": self._embedder.provider_name,
                    },
                )
        except Exception as exc:
            logger.warning("Failed writing AI_RAG_TRACE audit log: %s", exc)


def _sse_event(event_name: str, data: dict[str, Any]) -> str:
    return f"event: {event_name}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"
