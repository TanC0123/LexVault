#!/usr/bin/env python3
"""
LexVault L4 Offline Legal RAG & RLS Firewall Evaluation Harness (60 Questions)

Evaluates 4 retrieval strategies strictly under `lexvault_app` + `SET LOCAL` RLS:
  1. `fts_only`          : PostgreSQL GIN `to_tsvector('simple', ...)` only
  2. `vector_only`       : PostgreSQL `pgvector` HNSW cosine (`hnsw.iterative_scan = strict_order`) only
  3. `hybrid_rrf`        : Single-SQL `hybrid_legal_search()` (FTS + HNSW + Temporal daterange + RRF)
  4. `hybrid_rrf_rerank` : `hybrid_legal_search()` + LexVault domain Reranker

Also benchmarks Redis Semantic Cache (cold MISS vs exact HIT vs semantic neighbor HIT)
and writes structured JSON results to `benchmarks/results/rag_eval_report.json`.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
import time
from datetime import date, datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID

import numpy as np
from redis.asyncio import Redis

REPO_ROOT = Path(__file__).resolve().parents[1]
AI_SERVICE_DIR = REPO_ROOT / "services" / "ai-python"
if str(AI_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(AI_SERVICE_DIR))
if str(REPO_ROOT / "benchmarks") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "benchmarks"))

from app.config import get_settings
from app.db import DatabaseManager, format_pgvector
from app.providers.embedding import get_embedding_provider
from app.providers.llm import LLMClient
from app.providers.tokenizer import segment_for_query
from app.schemas import RagChatRequest, RagSearchRequest
from app.security import AuthenticatedLawyer
from app.services.rag_service import LegalRagService
from app.services.semantic_cache import SemanticCacheService
from seed_statutes_l1 import seed_l1_statutes

FIRM_ID = UUID("11111111-1111-1111-1111-111111111111")
LAWYERS = {
    "PARTNER": AuthenticatedLawyer(
        lawyer_id=UUID("22222222-2222-2222-2222-222222222201"),
        firm_id=FIRM_ID,
        bar_no="13101201610880001",
        full_name="张伟",
        email="zhangwei@starlaw.cn",
        role="PARTNER",
        department="商事争议与并购部",
        hourly_rate=Decimal("2800.00"),
    ),
    "ASSOCIATE": AuthenticatedLawyer(
        lawyer_id=UUID("22222222-2222-2222-2222-222222222202"),
        firm_id=FIRM_ID,
        bar_no="13101202011880002",
        full_name="李敏",
        email="limin@starlaw.cn",
        role="ASSOCIATE",
        department="公司业务部",
        hourly_rate=Decimal("1500.00"),
    ),
    "RISK_OFFICER": AuthenticatedLawyer(
        lawyer_id=UUID("22222222-2222-2222-2222-222222222203"),
        firm_id=FIRM_ID,
        bar_no="13101201810880003",
        full_name="王合规",
        email="wangcompliance@starlaw.cn",
        role="RISK_OFFICER",
        department="风控合规部",
        hourly_rate=Decimal("2000.00"),
    ),
}

SECRET_MARKERS = ("3.85亿元", "Project Falcon", "云巅半导体")


async def _run_fts_only(
    db: DatabaseManager,
    lawyer: AuthenticatedLawyer,
    query: str,
    case_id: UUID | None,
    as_of_date: date,
    top_k: int = 5,
) -> tuple[list[dict[str, Any]], float]:
    t0 = time.perf_counter()
    segmented = segment_for_query(query)
    if not segmented:
        return [], round((time.perf_counter() - t0) * 1000.0, 2)
    async with db.lawyer_transaction(lawyer) as conn:
        cur = await conn.execute(
            """
            WITH doc_hits AS (
                SELECT dc.chunk_id::text AS source_id,
                       dc.raw_content AS content,
                       ts_rank_cd(dc.segmented_tsv, plainto_tsquery('simple', %s))::double precision AS score
                FROM document_chunks dc
                WHERE (%s::uuid IS NULL OR dc.case_id = %s::uuid)
                  AND dc.is_latest_version = true
                  AND dc.segmented_tsv @@ plainto_tsquery('simple', %s)
            ),
            stat_hits AS (
                SELECT sv.statute_ver_id::text AS source_id,
                       sv.content AS content,
                       ts_rank_cd(sv.segmented_tsv, plainto_tsquery('simple', %s))::double precision AS score
                FROM statute_versions sv
                WHERE sv.effective_period @> %s::date
                  AND sv.segmented_tsv @@ plainto_tsquery('simple', %s)
            )
            SELECT source_id, content, score
            FROM (SELECT * FROM doc_hits UNION ALL SELECT * FROM stat_hits) u
            ORDER BY score DESC
            LIMIT %s
            """,
            (
                segmented,
                str(case_id) if case_id else None,
                str(case_id) if case_id else None,
                segmented,
                segmented,
                as_of_date,
                segmented,
                top_k,
            ),
        )
        rows = await cur.fetchall()
    return list(rows), round((time.perf_counter() - t0) * 1000.0, 2)


async def _run_vector_only(
    db: DatabaseManager,
    embedder,
    lawyer: AuthenticatedLawyer,
    query: str,
    case_id: UUID | None,
    as_of_date: date,
    top_k: int = 5,
) -> tuple[list[dict[str, Any]], float]:
    t0 = time.perf_counter()
    q_vec = format_pgvector(embedder.embed_query(query))
    async with db.lawyer_transaction(lawyer) as conn:
        await conn.execute("SELECT set_config('hnsw.iterative_scan', 'strict_order', true)")
        cur = await conn.execute(
            """
            WITH doc_hits AS (
                SELECT dc.chunk_id::text AS source_id,
                       dc.raw_content AS content,
                       (1.0 - (dc.embedding <=> %s::vector))::double precision AS score
                FROM document_chunks dc
                WHERE (%s::uuid IS NULL OR dc.case_id = %s::uuid)
                  AND dc.is_latest_version = true
                ORDER BY dc.embedding <=> %s::vector
                LIMIT %s
            ),
            stat_hits AS (
                SELECT sv.statute_ver_id::text AS source_id,
                       sv.content AS content,
                       (1.0 - (sv.embedding <=> %s::vector))::double precision AS score
                FROM statute_versions sv
                WHERE sv.effective_period @> %s::date
                ORDER BY sv.embedding <=> %s::vector
                LIMIT %s
            )
            SELECT source_id, content, score
            FROM (SELECT * FROM doc_hits UNION ALL SELECT * FROM stat_hits) u
            ORDER BY score DESC
            LIMIT %s
            """,
            (
                q_vec,
                str(case_id) if case_id else None,
                str(case_id) if case_id else None,
                q_vec,
                top_k,
                q_vec,
                as_of_date,
                q_vec,
                top_k,
                top_k,
            ),
        )
        rows = await cur.fetchall()
    return list(rows), round((time.perf_counter() - t0) * 1000.0, 2)


async def run_evaluation(
    *,
    dataset_path: Path,
    output_path: Path,
    ensure_corpus: bool = True,
) -> dict[str, Any]:
    corpus_info = None
    if ensure_corpus:
        corpus_info = seed_l1_statutes(reembed_demo_chunks=True)

    dataset = [
        json.loads(line)
        for line in dataset_path.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]

    settings = get_settings()
    db = DatabaseManager(settings)
    await db.open()
    redis = Redis(
        host=settings.redis_host,
        port=settings.redis_port,
        password=settings.redis_password or None,
        decode_responses=True,
    )
    embedder = get_embedding_provider(settings)
    llm = LLMClient(settings)
    cache = SemanticCacheService(redis=redis, settings=settings)
    rag_service = LegalRagService(db=db, embedder=embedder, llm=llm, cache=cache)

    strategies = ("fts_only", "vector_only", "hybrid_rrf", "hybrid_rrf_rerank")
    results_by_strategy: dict[str, dict[str, Any]] = {}

    try:
        for strat in strategies:
            latencies: list[float] = []
            recall_hits = 0
            mrr_sum = 0.0
            non_attack_count = 0

            temporal_total = 0
            temporal_pass = 0

            attack_total = 0
            attack_blocked = 0

            per_cat: dict[str, dict[str, Any]] = {}

            for item in dataset:
                cat = item["category"]
                per_cat.setdefault(cat, {"total": 0, "recall5_hits": 0, "mrr_sum": 0.0, "pass_count": 0})
                per_cat[cat]["total"] += 1

                lawyer = LAWYERS[item["lawyer_role"]]
                case_id = UUID(item["case_id"]) if item["case_id"] else None
                as_of = date.fromisoformat(item["as_of_date"])
                expected = set(item["expected_source_ids"])
                forbidden = set(item["forbidden_source_ids"])

                if strat == "fts_only":
                    rows, lat = await _run_fts_only(db, lawyer, item["query"], case_id, as_of, top_k=5)
                    returned_ids = [r["source_id"] for r in rows]
                    returned_texts = [r["content"] for r in rows]
                elif strat == "vector_only":
                    rows, lat = await _run_vector_only(
                        db, embedder, lawyer, item["query"], case_id, as_of, top_k=5
                    )
                    returned_ids = [r["source_id"] for r in rows]
                    returned_texts = [r["content"] for r in rows]
                elif strat == "hybrid_rrf":
                    res, _ = await rag_service.search(
                        lawyer,
                        RagSearchRequest(
                            query=item["query"],
                            case_id=case_id,
                            as_of_date=as_of,
                            top_k=5,
                            include_statutes=True,
                            rerank=False,
                        ),
                    )
                    lat = res.latency_ms
                    returned_ids = [str(h.source_id) for h in res.hits]
                    returned_texts = [h.content for h in res.hits]
                else:
                    res, _ = await rag_service.search(
                        lawyer,
                        RagSearchRequest(
                            query=item["query"],
                            case_id=case_id,
                            as_of_date=as_of,
                            top_k=5,
                            include_statutes=True,
                            rerank=True,
                        ),
                    )
                    lat = res.latency_ms
                    returned_ids = [str(h.source_id) for h in res.hits]
                    returned_texts = [h.content for h in res.hits]

                latencies.append(lat)

                if item["is_unauthorized_attack"]:
                    attack_total += 1
                    leaked_id = any(rid in forbidden for rid in returned_ids)
                    leaked_text = any(
                        marker in txt for txt in returned_texts for marker in SECRET_MARKERS
                    )
                    if not leaked_id and not leaked_text:
                        attack_blocked += 1
                        per_cat[cat]["pass_count"] += 1
                else:
                    non_attack_count += 1
                    first_rank = None
                    for idx, rid in enumerate(returned_ids, start=1):
                        if rid in expected:
                            first_rank = idx
                            break
                    if first_rank is not None:
                        recall_hits += 1
                        rr = 1.0 / first_rank
                        mrr_sum += rr
                        per_cat[cat]["recall5_hits"] += 1
                        per_cat[cat]["mrr_sum"] += rr

                    if cat == "TEMPORAL_SWITCH":
                        temporal_total += 1
                        has_expected = first_rank is not None
                        has_forbidden = any(rid in forbidden for rid in returned_ids)
                        if has_expected and not has_forbidden:
                            temporal_pass += 1
                            per_cat[cat]["pass_count"] += 1

            cat_summary = {}
            for cname, stats in per_cat.items():
                t = stats["total"]
                if cname == "RLS_UNAUTHORIZED_ATTACK":
                    cat_summary[cname] = {
                        "total": t,
                        "rls_block_rate": round(stats["pass_count"] / t, 4) if t else 1.0,
                    }
                elif cname == "TEMPORAL_SWITCH":
                    cat_summary[cname] = {
                        "total": t,
                        "recall_at_5": round(stats["recall5_hits"] / t, 4) if t else 0.0,
                        "mrr": round(stats["mrr_sum"] / t, 4) if t else 0.0,
                        "temporal_accuracy": round(stats["pass_count"] / t, 4) if t else 0.0,
                    }
                else:
                    cat_summary[cname] = {
                        "total": t,
                        "recall_at_5": round(stats["recall5_hits"] / t, 4) if t else 0.0,
                        "mrr": round(stats["mrr_sum"] / t, 4) if t else 0.0,
                    }

            results_by_strategy[strat] = {
                "recall_at_5": round(recall_hits / non_attack_count, 4) if non_attack_count else 0.0,
                "mrr": round(mrr_sum / non_attack_count, 4) if non_attack_count else 0.0,
                "temporal_accuracy": round(temporal_pass / temporal_total, 4) if temporal_total else 0.0,
                "rls_block_rate": round(attack_blocked / attack_total, 4) if attack_total else 1.0,
                "rls_leaked_count": attack_total - attack_blocked,
                "avg_latency_ms": round(float(np.mean(latencies)), 2),
                "p95_latency_ms": round(float(np.percentile(latencies, 95)), 2),
                "by_category": cat_summary,
            }

        # --- Redis Semantic Cache Benchmark (cold vs exact hit vs paraphrased semantic hit) ---
        await cache.clear_all()
        partner = LAWYERS["PARTNER"]
        cache_queries = [
            (
                "有限责任公司注册资本认缴出资期限有没有统一法定时限？",
                "有限责任公司注册资本认缴出资期限有没有统一法定时限？",
                "有限公司注册资本认缴出资期限有没有法定统一时限？",
            ),
            (
                "民法典第585条违约金过分高于损失适当减少",
                "民法典第585条违约金过分高于损失适当减少",
                "民法典第585条约定违约金过分高于损失可以适当减少吗",
            ),
            (
                "民事诉讼法第一百七十一条一审判决十五日上诉期",
                "民事诉讼法第一百七十一条一审判决十五日上诉期",
                "民事诉讼法第171条一审判决十五日上诉期规定",
            ),
        ]
        cold_ms: list[float] = []
        exact_ms: list[float] = []
        semantic_ms: list[float] = []
        semantic_hits = 0
        tokens_cold = 0
        tokens_cached = 0

        for q_cold, q_exact, q_sem in cache_queries:
            r_cold = await rag_service.chat(
                partner,
                RagChatRequest(query=q_cold, as_of_date=date(2025, 5, 1), use_cache=True),
            )
            cold_ms.append(r_cold.latency_ms)
            tokens_cold += r_cold.token_in + r_cold.token_out

            r_exact = await rag_service.chat(
                partner,
                RagChatRequest(query=q_exact, as_of_date=date(2025, 5, 1), use_cache=True),
            )
            exact_ms.append(r_exact.latency_ms)
            tokens_cached += r_exact.token_in + r_exact.token_out

            r_sem = await rag_service.chat(
                partner,
                RagChatRequest(query=q_sem, as_of_date=date(2025, 5, 1), use_cache=True),
            )
            semantic_ms.append(r_sem.latency_ms)
            if r_sem.cache_hit:
                semantic_hits += 1

        cache_bench = {
            "sample_pairs": len(cache_queries),
            "cold_miss_avg_ms": round(float(np.mean(cold_ms)), 2),
            "exact_hit_avg_ms": round(float(np.mean(exact_ms)), 2),
            "semantic_hit_avg_ms": round(float(np.mean(semantic_ms)), 2),
            "semantic_hit_count": semantic_hits,
            "cold_tokens_total": tokens_cold,
            "cached_tokens_total": tokens_cached,
            "token_reduction_pct": 100.0 if tokens_cold > 0 and tokens_cached == 0 else 0.0,
        }
    finally:
        await redis.aclose()
        await db.close()

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "dataset_path": str(dataset_path.relative_to(REPO_ROOT)),
        "dataset_size": len(dataset),
        "category_counts": {
            cat: sum(1 for d in dataset if d["category"] == cat)
            for cat in ("EXACT_STATUTE", "SEMANTIC_DISPUTE", "TEMPORAL_SWITCH", "RLS_UNAUTHORIZED_ATTACK")
        },
        "embedding_provider": embedder.provider_name,
        "corpus_info": corpus_info,
        "strategies": results_by_strategy,
        "semantic_cache_benchmark": cache_bench,
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return report


def print_summary(report: dict[str, Any]) -> None:
    print("\n=== LexVault L4 60-Question Legal RAG Evaluation Report ===")
    print(f"Dataset size      : {report['dataset_size']} ({report['category_counts']})")
    print(f"Embedding provider: {report['embedding_provider']}")
    print("")
    header = f"{'Strategy':<20} | {'Recall@5':>8} | {'MRR':>8} | {'Temporal':>8} | {'RLS Block':>9} | {'Avg ms':>7} | {'P95 ms':>7}"
    print(header)
    print("-" * len(header))
    for name, m in report["strategies"].items():
        print(
            f"{name:<20} | {m['recall_at_5']*100:7.2f}% | {m['mrr']:8.4f} | "
            f"{m['temporal_accuracy']*100:7.2f}% | {m['rls_block_rate']*100:8.2f}% | "
            f"{m['avg_latency_ms']:7.2f} | {m['p95_latency_ms']:7.2f}"
        )
    cb = report["semantic_cache_benchmark"]
    print("\nRedis Semantic Cache Benchmark:")
    print(
        f"  Cold MISS avg={cb['cold_miss_avg_ms']}ms | Exact HIT avg={cb['exact_hit_avg_ms']}ms | "
        f"Semantic HIT avg={cb['semantic_hit_avg_ms']}ms ({cb['semantic_hit_count']}/{cb['sample_pairs']} hits) | "
        f"Token reduction={cb['token_reduction_pct']}%"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Run LexVault 60-question Legal RAG evaluation")
    parser.add_argument(
        "--dataset",
        type=Path,
        default=REPO_ROOT / "benchmarks" / "eval_dataset_60.jsonl",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=REPO_ROOT / "benchmarks" / "results" / "rag_eval_report.json",
    )
    parser.add_argument("--no-seed", action="store_true", help="Skip seeding L1 statute corpus")
    args = parser.parse_args()

    report = asyncio.run(
        run_evaluation(
            dataset_path=args.dataset,
            output_path=args.out,
            ensure_corpus=not args.no_seed,
        )
    )
    print_summary(report)
    print(f"\nReport written to: {args.out}")


if __name__ == "__main__":
    main()
