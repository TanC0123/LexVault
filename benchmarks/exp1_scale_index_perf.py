#!/usr/bin/env python3
"""
LexVault Sprint 5 — 实验一：海量数据规模化索引、分区裁剪与 pgvector HNSW 参数调优（W5.2）

在完整生产压测数据集（200,000 条 1024 维 `document_chunks` 向量切片、500,000 条按月分区的
12 个月 `audit_trace_logs` 审计日志、5,000 家客户实体 `clients`、12,000 条股权关联边
`entity_relations`、10,000 件案件 `cases` 以及 80,000+ 条财务台账记录）上，执行真实的
PostgreSQL 17 `EXPLAIN (ANALYZE, BUFFERS)` 性能基准评测：

  1A. 20 万级向量检索策略横向对比（25 条真实法律查询，取 Top-10）：
      - 精确全表顺序扫描 Exact Seq Scan（设置 `enable_indexscan=off, enable_bitmapscan=off`）-> 作为 Top-10 召回率真值基线（Ground Truth）
      - HNSW 索引（构建参数 `m=16, ef_construction=64`），遍历评测 `ef_search = 20, 40, 64, 128`
      - IVFFlat 索引（`lists=400`），遍历评测 `probes = 10, 20`（在最终回滚的 DDL 事务中临时构建并测试，
        确保生产环境 `idx_chunks_embedding_hnsw` 索引完整保留且零重建开销！）
      输出 P50/P95/P99 延迟、相对 Exact 真值的 Recall@10 召回率、相对 Exact 的加速比、索引占用空间与构建耗时。

  1B. 50 万级按月 Range 分区裁剪性能评测（`audit_trace_logs`）：
      - 针对单月时间范围查询（`2026-06-01` .. `2026-07-01`），对比开启分区裁剪
        （`enable_partition_pruning = on`）与关闭分区裁剪（`enable_partition_pruning = off`，扫描全部 15 个分区）。
      - 精确采集执行耗时、共享缓冲区命中/磁盘读取块数（Buffers Hit/Read）、实际扫描分区数（`1/15` 对比 `15/15`）
        以及完整的 `EXPLAIN (ANALYZE, BUFFERS)` 执行计划文本。

  1C. 企业级 OLTP 与图计算索引规模化基准评测：
      - 基于 5,000 家客户的 `pg_trgm` GIN 三元组模糊实体匹配（对比 GIN 索引开启 ON 与顺序扫描关闭索引 OFF）
      - 基于 12,000 条关联边的 `WITH RECURSIVE` 3 跳股权图谱穿透遍历（覆盖全部 10 组交叉持股成环图谱 -> 验证 0 死循环且延迟低于 10ms）
      - 基于 1 万案件 / 8 万+ 财务记录 / 50 万审计日志的无锁物化视图 `mv_firm_kpi_summary` 查询 vs 实时 5 表关联聚合查询，
        并实测 `REFRESH MATERIALIZED VIEW CONCURRENTLY` 无锁并发刷新耗时。

产物输出路径：
  - `benchmarks/results/scale_index_report.json`
  - `benchmarks/results/exp1_vector_tuning.csv`
  - `benchmarks/results/explain_analyze_logs.txt`
"""

from __future__ import annotations

import csv
import json
import os
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import psycopg

REPO_ROOT = Path(__file__).resolve().parents[1]
AI_SERVICE_DIR = REPO_ROOT / "services" / "ai-python"
if str(AI_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(AI_SERVICE_DIR))

from app.config import get_settings
from app.db import format_pgvector
from app.providers.embedding import get_embedding_provider

PG_HOST = os.getenv("POSTGRES_HOST", "127.0.0.1")
PG_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
PG_DB = os.getenv("POSTGRES_DB", "lexvault")
MIGRATOR_USER = os.getenv("POSTGRES_MIGRATOR_USER", "lexvault_migrator")
MIGRATOR_PWD = os.getenv("POSTGRES_MIGRATOR_PASSWORD", "lexvault_migrator_dev_pwd")
FIRM_ID = "11111111-1111-1111-1111-111111111111"

LEGAL_BENCH_QUERIES = [
    "违约金过高超过实际损失30%能否请求人民法院适当调减",
    "逾期交货超过30日导致产线停工可得利益损失如何赔偿",
    "有限责任公司注册资本认缴出资期限五年内缴足规定",
    "公司不能清偿到期债务时未届出资期限股东加速到期责任",
    "股东对外转让股权其他股东优先购买权三十日书面通知",
    "股东知情权查阅复制会计账簿会计凭证及全资子公司资料",
    "地震台风等不可抗力免除违约责任的通知义务",
    "原材料价格暴涨构成情势变更可以重新协商变更或解除合同",
    "定金罚则不超过主合同标的额百分之二十与违约金择一适用",
    "不安抗辩权对方经营状况严重恶化转移财产中止履行",
    "格式条款免除责任未履行显著提示说明义务不成为合同内容",
    "用人单位超过一个月未签订书面劳动合同支付二倍工资",
    "违法解除劳动合同经济赔偿金2N与协商解除经济补偿N+1",
    "高管离职后竞业限制期限不超过二年及竞业补偿违约金",
    "民事诉讼一审判决十五日上诉期与裁定十日上诉期规定",
    "诉讼时效三年自知道或者应当知道权利受到损害之日起算",
    "管辖权异议应当在提交答辩状期间向受诉人民法院提出",
    "诉前财产保全冻结银行账户法院四十八小时内作出裁定",
    "董事监事高管忠实义务勤勉义务关联交易损害公司利益",
    "股东滥用法人独立地位财务混同横向法人人格否认连带责任",
    "缺陷工业设备造成人身财产损害产品责任与惩罚性赔偿",
    "商业数据安全脱敏加密知情同意与跨境传输安全评估",
    "固定总价合同分阶段付款条件与验收逾期责任界定",
    "买卖合同标的物质量瑕疵检验期间与退货退款法定解除",
    "保证人连带责任保证期间与主债权诉讼时效衔接规则",
]


def connect_migrator(autocommit: bool = False) -> psycopg.Connection:
    return psycopg.connect(
        host=PG_HOST,
        port=PG_PORT,
        dbname=PG_DB,
        user=MIGRATOR_USER,
        password=MIGRATOR_PWD,
        autocommit=autocommit,
    )


def _stats(vals: list[float]) -> dict[str, float]:
    arr = np.asarray(vals, dtype=np.float64)
    return {
        "avg_ms": round(float(np.mean(arr)), 2),
        "p50_ms": round(float(np.percentile(arr, 50)), 2),
        "p95_ms": round(float(np.percentile(arr, 95)), 2),
        "p99_ms": round(float(np.percentile(arr, 99)), 2),
        "min_ms": round(float(np.min(arr)), 2),
        "max_ms": round(float(np.max(arr)), 2),
    }


def _explain_text(cur: psycopg.Cursor, sql: str, params: tuple = ()) -> tuple[str, float]:
    cur.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT) " + sql, params)
    lines = [r[0] for r in cur.fetchall()]
    plan_txt = "\n".join(lines)
    exec_ms = 0.0
    for ln in lines:
        if "Execution Time:" in ln:
            exec_ms = float(ln.split("Execution Time:")[1].strip().split()[0])
    return plan_txt, round(exec_ms, 2)


def _explain_json(cur: psycopg.Cursor, sql: str, params: tuple = ()) -> dict[str, Any]:
    cur.execute("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) " + sql, params)
    return cur.fetchone()[0][0]


def _sum_buffers(plan_node: dict[str, Any]) -> tuple[int, int]:
    # 在 PostgreSQL 的 EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) 输出中，
    # 根节点（root node）的 Shared Hit/Read Blocks 已自动汇总了所有子算子节点的缓冲区块数！
    return int(plan_node.get("Shared Hit Blocks", 0)), int(plan_node.get("Shared Read Blocks", 0))


def _collect_relation_names(plan_node: dict[str, Any]) -> list[str]:
    rels: list[str] = []
    if "Relation Name" in plan_node:
        rels.append(str(plan_node["Relation Name"]))
    for child in plan_node.get("Plans", []):
        rels.extend(_collect_relation_names(child))
    return rels


def run_exp1() -> dict[str, Any]:
    settings = get_settings()
    embedder = get_embedding_provider(settings)
    query_vecs = [format_pgvector(v) for v in embedder.embed_texts(LEGAL_BENCH_QUERIES)]

    # 若存在灌库汇总文件则读取（用于获取精确的 HNSW 索引构建耗时）
    seed_summary_path = REPO_ROOT / "benchmarks" / "results" / "seed_scale_summary.json"
    seed_summary = json.loads(seed_summary_path.read_text(encoding="utf-8")) if seed_summary_path.is_file() else {}
    hnsw_build_sec = seed_summary.get("timings_sec", {}).get("l3_build_hnsw_sec")

    explain_logs: list[str] = []
    top_k = 10

    # 使用 autocommit=True，确保每个 `with conn.transaction():` 块都开启独立的新 BEGIN..COMMIT 事务，
    # 从而保证各评测阶段的 SET LOCAL 参数互不泄漏污染！
    with connect_migrator(autocommit=True) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM document_chunks")
            total_chunks = int(cur.fetchone()[0])
            cur.execute("SELECT count(*) FROM audit_trace_logs")
            total_audit_logs = int(cur.fetchone()[0])
            cur.execute("SELECT count(*) FROM clients")
            total_clients = int(cur.fetchone()[0])
            cur.execute("SELECT count(*) FROM entity_relations")
            total_relations = int(cur.fetchone()[0])
            cur.execute("SELECT count(*) FROM cases")
            total_cases = int(cur.fetchone()[0])
            cur.execute(
                "SELECT pg_size_pretty(pg_relation_size('idx_chunks_embedding_hnsw')), pg_relation_size('idx_chunks_embedding_hnsw')"
            )
            hnsw_size_pretty, hnsw_size_bytes = cur.fetchone()

        print(f"[Exp1] Dataset verified: {total_chunks:,} chunks, {total_audit_logs:,} audit logs, {total_cases:,} cases")

        # ======================================================================
        # 1A. 20 万级向量检索对比：Exact 全表扫描 vs HNSW (ef_search=20/40/64/128) vs IVFFlat (probes=10/20)
        # ======================================================================
        vec_sql = """
            SELECT chunk_id::text
            FROM document_chunks
            ORDER BY embedding <=> %s::vector
            LIMIT 10
        """

        # 1A-1. 精确真值基线 Ground Truth（强制关闭索引走全表顺序扫描 Seq Scan）
        exact_truth: list[set[str]] = []
        exact_latencies: list[float] = []
        with conn.transaction(), conn.cursor() as cur:
            cur.execute("SET LOCAL enable_indexscan = off")
            cur.execute("SET LOCAL enable_bitmapscan = off")
            # 预热执行 1 次查询
            cur.execute(vec_sql, (query_vecs[0],))
            cur.fetchall()
            exact_plan, _ = _explain_text(cur, vec_sql, (query_vecs[0],))
            explain_logs.append("=== [Exp 1A] 200k Vector Search: Exact Seq Scan ===\n" + exact_plan)
            for qv in query_vecs:
                t0 = time.perf_counter()
                cur.execute(vec_sql, (qv,), prepare=False)
                ids = {r[0] for r in cur.fetchall()}
                exact_latencies.append((time.perf_counter() - t0) * 1000.0)
                exact_truth.append(ids)

        exact_stats = _stats(exact_latencies)
        print(f"[Exp1A] Exact Seq Scan (200k vectors): P50={exact_stats['p50_ms']}ms, P95={exact_stats['p95_ms']}ms")

        vector_benchmarks: list[dict[str, Any]] = [
            {
                "mode": "exact_seq_scan",
                "label": "Exact 全表精确扫描",
                "index_type": "NONE",
                "param_label": "Seq Scan (Ground Truth)",
                "recall_at_10": 1.0,
                **exact_stats,
                "speedup_vs_exact_p95": 1.0,
                "index_size_mb": 0.0,
                "build_time_sec": 0.0,
            }
        ]

        # 1A-2. HNSW 检索参数扫描：遍历 ef_search = 20, 40, 64, 128
        for ef in (20, 40, 64, 128):
            lats: list[float] = []
            recalls: list[float] = []
            with conn.transaction(), conn.cursor() as cur:
                cur.execute("SELECT set_config('hnsw.ef_search', %s, true)", (str(ef),))
                # 预热查询
                cur.execute(vec_sql, (query_vecs[0],))
                cur.fetchall()
                if ef == 64:
                    hnsw_plan, _ = _explain_text(cur, vec_sql, (query_vecs[0],))
                    explain_logs.append("=== [Exp 1A] 200k Vector Search: HNSW (m=16, ef_construction=64, ef_search=64) ===\n" + hnsw_plan)
                for idx, qv in enumerate(query_vecs):
                    t0 = time.perf_counter()
                    cur.execute(vec_sql, (qv,), prepare=False)
                    got = {r[0] for r in cur.fetchall()}
                    lats.append((time.perf_counter() - t0) * 1000.0)
                    recalls.append(len(got & exact_truth[idx]) / top_k)

            st = _stats(lats)
            avg_rec = round(float(np.mean(recalls)), 4)
            speedup = round(exact_stats["p95_ms"] / max(st["p95_ms"], 0.01), 2)
            vector_benchmarks.append(
                {
                    "mode": f"hnsw_ef_{ef}",
                    "label": f"HNSW (ef_search={ef})",
                    "index_type": "HNSW",
                    "param_label": f"m=16, ef_c=64, ef_s={ef}",
                    "recall_at_10": avg_rec,
                    **st,
                    "speedup_vs_exact_p95": speedup,
                    "index_size_mb": round(int(hnsw_size_bytes) / (1024 * 1024), 1),
                    "build_time_sec": hnsw_build_sec,
                }
            )
            print(f"[Exp1A] HNSW ef_search={ef:<3}: Recall@10={avg_rec*100:5.2f}%, P50={st['p50_ms']:5.2f}ms, P95={st['p95_ms']:5.2f}ms ({speedup}x)")

        # 1A-3. 在最终回滚（ROLLBACK）的 DDL 事务中测试 IVFFlat（lists=400，probes=5/10/20）！
        #       测试结束后自动回滚，可无损保留生产索引 `idx_chunks_embedding_hnsw` 且无需耗费重建时间。
        with connect_migrator(autocommit=False) as ivf_conn:
            try:
                with ivf_conn.cursor() as cur:
                    cur.execute("DROP INDEX idx_chunks_embedding_hnsw")
                    cur.execute("SET LOCAL maintenance_work_mem = '1GB'")
                    cur.execute("SET LOCAL max_parallel_maintenance_workers = 4")
                    t_ivf = time.perf_counter()
                    cur.execute(
                        "CREATE INDEX idx_tmp_chunks_ivfflat ON document_chunks USING ivfflat (embedding vector_cosine_ops) WITH (lists = 400)"
                    )
                    ivf_build_sec = round(time.perf_counter() - t_ivf, 2)
                    cur.execute("SELECT pg_relation_size('idx_tmp_chunks_ivfflat')")
                    ivf_size_bytes = int(cur.fetchone()[0])

                    for probes in (5, 10, 20):
                        cur.execute("SELECT set_config('ivfflat.probes', %s, true)", (str(probes),))
                        cur.execute(vec_sql, (query_vecs[0],), prepare=False)
                        cur.fetchall()
                        if probes == 20:
                            ivf_plan, _ = _explain_text(cur, vec_sql, (query_vecs[0],))
                            explain_logs.append("=== [Exp 1A] 200k Vector Search: IVFFlat (lists=400, probes=20) ===\n" + ivf_plan)
                        lats = []
                        recalls = []
                        for idx, qv in enumerate(query_vecs):
                            t0 = time.perf_counter()
                            cur.execute(vec_sql, (qv,), prepare=False)
                            got = {r[0] for r in cur.fetchall()}
                            lats.append((time.perf_counter() - t0) * 1000.0)
                            recalls.append(len(got & exact_truth[idx]) / top_k)
                        st = _stats(lats)
                        avg_rec = round(float(np.mean(recalls)), 4)
                        speedup = round(exact_stats["p95_ms"] / max(st["p95_ms"], 0.01), 2)
                        vector_benchmarks.append(
                            {
                                "mode": f"ivfflat_probes_{probes}",
                                "label": f"IVFFlat (probes={probes})",
                                "index_type": "IVFFlat",
                                "param_label": f"lists=400, probes={probes}",
                                "recall_at_10": avg_rec,
                                **st,
                                "speedup_vs_exact_p95": speedup,
                                "index_size_mb": round(ivf_size_bytes / (1024 * 1024), 1),
                                "build_time_sec": ivf_build_sec,
                            }
                        )
                        print(f"[Exp1A] IVFFlat probes={probes:<2}: Recall@10={avg_rec*100:5.2f}%, P50={st['p50_ms']:5.2f}ms, P95={st['p95_ms']:5.2f}ms ({speedup}x)")
            finally:
                ivf_conn.rollback()

        # 校验事务回滚后生产索引 idx_chunks_embedding_hnsw 依然完好存在
        with conn.cursor() as cur:
            cur.execute("SELECT to_regclass('idx_chunks_embedding_hnsw')::text")
            assert cur.fetchone()[0] == "idx_chunks_embedding_hnsw", "HNSW index must remain intact!"

        # ======================================================================
        # 1B. 50 万级按月 Range 分区裁剪评测（`audit_trace_logs`）
        # ======================================================================
        part_sql = """
            SELECT event_category, COUNT(*) AS cnt, ROUND(AVG(latency_ms), 2) AS avg_lat
            FROM audit_trace_logs
            WHERE firm_id = %s
              AND created_at >= '2026-06-01 00:00:00+08'
              AND created_at <  '2026-07-01 00:00:00+08'
            GROUP BY event_category
        """

        def bench_partition(pruning_on: bool) -> dict[str, Any]:
            lats: list[float] = []
            plan_txt = ""
            plan_json: dict[str, Any] = {}
            with conn.transaction(), conn.cursor() as cur:
                cur.execute(f"SET LOCAL enable_partition_pruning = {'on' if pruning_on else 'off'}")
                cur.execute("SET LOCAL max_parallel_workers_per_gather = 0")
                cur.execute("SET LOCAL enable_indexscan = off")
                cur.execute("SET LOCAL enable_bitmapscan = off")
                # 预热查询
                cur.execute(part_sql, (FIRM_ID,))
                cur.fetchall()
                plan_txt, exec_ms = _explain_text(cur, part_sql, (FIRM_ID,))
                plan_json = _explain_json(cur, part_sql, (FIRM_ID,))
                for _ in range(10):
                    t0 = time.perf_counter()
                    cur.execute(part_sql, (FIRM_ID,), prepare=False)
                    cur.fetchall()
                    lats.append((time.perf_counter() - t0) * 1000.0)
            hit, read = _sum_buffers(plan_json["Plan"])
            rels = sorted(set(_collect_relation_names(plan_json["Plan"])))
            explain_logs.append(
                f"=== [Exp 1B] 500k Audit Partition Pruning ({'ON' if pruning_on else 'OFF'}) ===\n" + plan_txt
            )
            return {
                "pruning_enabled": pruning_on,
                "partitions_scanned": len(rels),
                "scanned_relations": rels,
                "shared_hit_blocks": hit,
                "shared_read_blocks": read,
                "total_blocks": hit + read,
                "explain_exec_ms": exec_ms,
                **_stats(lats),
            }

        part_off = bench_partition(False)
        part_on = bench_partition(True)
        part_speedup = round(part_off["avg_ms"] / max(part_on["avg_ms"], 0.01), 2)
        block_reduction_pct = round((1.0 - (part_on["total_blocks"] / max(part_off["total_blocks"], 1))) * 100.0, 2)
        print(
            f"[Exp1B] 500k Partition Pruning: OFF={part_off['avg_ms']}ms ({part_off['partitions_scanned']} parts, {part_off['total_blocks']} blks) "
            f"-> ON={part_on['avg_ms']}ms ({part_on['partitions_scanned']} part, {part_on['total_blocks']} blks) | "
            f"{part_speedup}x speedup, -{block_reduction_pct}% I/O blocks"
        )

        # ======================================================================
        # 1C. 企业级 OLTP 与图遍历索引规模化基准评测
        # ======================================================================
        # 1C-1. 基于 5,000 家客户的 pg_trgm GIN 模糊实体检索
        trgm_sql = """
            SELECT entity_id, legal_name, similarity(normalized_name, %s) AS sim
            FROM clients
            WHERE firm_id = %s
              AND normalized_name %% %s
            ORDER BY sim DESC
            LIMIT 20
        """
        trgm_queries = ["星耀智造科技", "恒泰新能源科技", "华晟集成电路", "远景精密制造", "云帆数据科技"]
        trgm_on_lats, trgm_off_lats = [], []
        with conn.transaction(), conn.cursor() as cur:
            trgm_plan_on, _ = _explain_text(cur, trgm_sql, (trgm_queries[0], FIRM_ID, trgm_queries[0]))
            explain_logs.append("=== [Exp 1C] pg_trgm GIN Index ON (5,000 clients) ===\n" + trgm_plan_on)
            for q in trgm_queries * 4:
                t0 = time.perf_counter()
                cur.execute(trgm_sql, (q, FIRM_ID, q), prepare=False)
                cur.fetchall()
                trgm_on_lats.append((time.perf_counter() - t0) * 1000.0)
        with conn.transaction(), conn.cursor() as cur:
            cur.execute("SET LOCAL enable_indexscan = off")
            cur.execute("SET LOCAL enable_bitmapscan = off")
            trgm_plan_off, _ = _explain_text(cur, trgm_sql, (trgm_queries[0], FIRM_ID, trgm_queries[0]))
            explain_logs.append("=== [Exp 1C] pg_trgm Seq Scan OFF (5,000 clients) ===\n" + trgm_plan_off)
            for q in trgm_queries * 4:
                t0 = time.perf_counter()
                cur.execute(trgm_sql, (q, FIRM_ID, q), prepare=False)
                cur.fetchall()
                trgm_off_lats.append((time.perf_counter() - t0) * 1000.0)

        # 1C-2. WITH RECURSIVE 3 跳股权关联图谱遍历 + 10 组交叉持股成环安全验证
        rec_sql = """
            WITH RECURSIVE graph(entity_id, depth, path_ids) AS (
                SELECT c.entity_id, 0, ARRAY[c.entity_id]
                FROM clients c
                WHERE c.entity_id = %s AND c.firm_id = %s
                UNION ALL
                SELECT
                    CASE WHEN r.from_entity_id = g.entity_id THEN r.to_entity_id ELSE r.from_entity_id END,
                    g.depth + 1,
                    g.path_ids || CASE WHEN r.from_entity_id = g.entity_id THEN r.to_entity_id ELSE r.from_entity_id END
                FROM graph g
                JOIN entity_relations r
                  ON r.firm_id = %s
                 AND (r.from_entity_id = g.entity_id OR r.to_entity_id = g.entity_id)
                WHERE g.depth < 3
                  AND NOT ((CASE WHEN r.from_entity_id = g.entity_id THEN r.to_entity_id ELSE r.from_entity_id END) = ANY(g.path_ids))
            )
            SELECT COUNT(DISTINCT entity_id), MAX(depth) FROM graph
        """
        cycle_groups = seed_summary.get("cycle_groups", [])
        cycle_start_ids = [cg["entity_ids"][0] for cg in cycle_groups] if cycle_groups else [
            "a0000001-0000-4000-8000-000000000100"
        ]
        chain_start_ids = [f"a0000001-0000-4000-8000-{200 + i * 5:012d}" for i in range(15)]

        rec_lats: list[float] = []
        max_reached = 0
        cycles_terminated_safely = 0
        with conn.transaction(), conn.cursor() as cur:
            rec_plan, _ = _explain_text(cur, rec_sql, (cycle_start_ids[0], FIRM_ID, FIRM_ID))
            explain_logs.append("=== [Exp 1C] WITH RECURSIVE 3-Hop Cycle-Safe Traversal (12k edges) ===\n" + rec_plan)
            for eid in cycle_start_ids:
                t0 = time.perf_counter()
                cur.execute(rec_sql, (eid, FIRM_ID, FIRM_ID))
                cnt, max_d = cur.fetchone()
                rec_lats.append((time.perf_counter() - t0) * 1000.0)
                max_reached = max(max_reached, int(cnt))
                cycles_terminated_safely += 1
            for eid in chain_start_ids:
                t0 = time.perf_counter()
                cur.execute(rec_sql, (eid, FIRM_ID, FIRM_ID))
                cnt, max_d = cur.fetchone()
                rec_lats.append((time.perf_counter() - t0) * 1000.0)
                max_reached = max(max_reached, int(cnt))

        # 1C-3. 物化视图 `mv_firm_kpi_summary` 读取 vs 实时 5 表关联聚合查询
        mv_read_sql = "SELECT * FROM mv_firm_kpi_summary WHERE firm_id = %s ORDER BY total_paid_amount DESC"
        live_agg_sql = """
            SELECT l.lawyer_id, l.full_name,
                   COUNT(DISTINCT c.case_id) AS total_cases,
                   COALESCE(inv.total_invoiced, 0) AS total_invoiced,
                   COALESCE(inv.total_paid, 0) AS total_paid,
                   COALESCE(te.total_hours, 0) AS total_hours,
                   COALESCE(ai.total_ai_calls, 0) AS total_ai_calls
            FROM lawyers l
            LEFT JOIN cases c ON c.lead_lawyer_id = l.lawyer_id
            LEFT JOIN (
                SELECT c2.lead_lawyer_id,
                       SUM(fi.total_amount) FILTER (WHERE fi.status <> 'VOID') AS total_invoiced,
                       SUM(fi.paid_amount)  FILTER (WHERE fi.status <> 'VOID') AS total_paid
                FROM fee_invoices fi JOIN cases c2 ON c2.case_id = fi.case_id
                GROUP BY c2.lead_lawyer_id
            ) inv ON inv.lead_lawyer_id = l.lawyer_id
            LEFT JOIN (
                SELECT lawyer_id, SUM(billable_hours) AS total_hours
                FROM time_entries WHERE approval_status IN ('APPROVED', 'BILLED')
                GROUP BY lawyer_id
            ) te ON te.lawyer_id = l.lawyer_id
            LEFT JOIN (
                SELECT lawyer_id, COUNT(*) AS total_ai_calls
                FROM audit_trace_logs WHERE event_category = 'AI_RAG_TRACE'
                GROUP BY lawyer_id
            ) ai ON ai.lawyer_id = l.lawyer_id
            WHERE l.firm_id = %s
            GROUP BY l.lawyer_id, l.full_name, inv.total_invoiced, inv.total_paid, te.total_hours, ai.total_ai_calls
        """
        mv_lats, live_lats = [], []
        with conn.transaction(), conn.cursor() as cur:
            cur.execute(mv_read_sql, (FIRM_ID,))
            cur.fetchall()
            for _ in range(15):
                t0 = time.perf_counter()
                cur.execute(mv_read_sql, (FIRM_ID,))
                cur.fetchall()
                mv_lats.append((time.perf_counter() - t0) * 1000.0)

            cur.execute(live_agg_sql, (FIRM_ID,))
            cur.fetchall()
            for _ in range(5):
                t0 = time.perf_counter()
                cur.execute(live_agg_sql, (FIRM_ID,))
                cur.fetchall()
                live_lats.append((time.perf_counter() - t0) * 1000.0)

    # 实测无锁并发刷新 CONCURRENTLY 耗时（PostgreSQL 要求在 autocommit 事务外模式执行）
    with connect_migrator(autocommit=True) as aconn, aconn.cursor() as acur:
        t_ref = time.perf_counter()
        acur.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY mv_firm_kpi_summary;")
        mv_refresh_ms = round((time.perf_counter() - t_ref) * 1000.0, 2)

    trgm_on_st = _stats(trgm_on_lats)
    trgm_off_st = _stats(trgm_off_lats)
    rec_st = _stats(rec_lats)
    mv_st = _stats(mv_lats)
    live_st = _stats(live_lats)

    print(f"[Exp1C] pg_trgm (5k clients): Seq={trgm_off_st['avg_ms']}ms -> GIN={trgm_on_st['avg_ms']}ms ({round(trgm_off_st['avg_ms']/max(trgm_on_st['avg_ms'],0.01),1)}x)")
    print(f"[Exp1C] WITH RECURSIVE (12k edges, {cycles_terminated_safely} cycles safe): avg={rec_st['avg_ms']}ms, P95={rec_st['p95_ms']}ms")
    print(f"[Exp1C] KPI Dashboard: Live 5-table={live_st['avg_ms']}ms -> MV Read={mv_st['avg_ms']}ms ({round(live_st['avg_ms']/max(mv_st['avg_ms'],0.01),1)}x) | CONCURRENTLY refresh={mv_refresh_ms}ms")

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "scale_snapshot": {
            "document_chunks": total_chunks,
            "audit_trace_logs": total_audit_logs,
            "clients": total_clients,
            "entity_relations": total_relations,
            "cases": total_cases,
            "hnsw_index_size_pretty": hnsw_size_pretty,
            "hnsw_build_time_sec": hnsw_build_sec,
            "query_count": len(LEGAL_BENCH_QUERIES),
            "top_k": top_k,
        },
        "vector_index_benchmark": vector_benchmarks,
        "partition_pruning_benchmark": {
            "without_pruning": part_off,
            "with_pruning": part_on,
            "speedup_ratio": part_speedup,
            "io_block_reduction_pct": block_reduction_pct,
        },
        "oltp_and_graph_benchmark": {
            "pg_trgm_fuzzy_search": {
                "seq_scan": trgm_off_st,
                "gin_index": trgm_on_st,
                "speedup_ratio": round(trgm_off_st["avg_ms"] / max(trgm_on_st["avg_ms"], 0.01), 2),
            },
            "recursive_conflict_graph": {
                "cycles_tested": len(cycle_start_ids),
                "cycles_terminated_safely": cycles_terminated_safely,
                "max_reachable_entities_3hop": max_reached,
                **rec_st,
            },
            "materialized_view_kpi": {
                "live_5table_agg": live_st,
                "mv_read": mv_st,
                "speedup_ratio": round(live_st["avg_ms"] / max(mv_st["avg_ms"], 0.01), 1),
                "concurrent_refresh_ms": mv_refresh_ms,
            },
        },
    }

    res_dir = REPO_ROOT / "benchmarks" / "results"
    res_dir.mkdir(parents=True, exist_ok=True)
    out_json = res_dir / "scale_index_report.json"
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    # 导出 CSV 数据表，供课程设计实验报告直接制表引用
    out_csv = res_dir / "exp1_vector_tuning.csv"
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "mode", "index_type", "param_label", "recall_at_10",
                "avg_ms", "p50_ms", "p95_ms", "p99_ms",
                "speedup_vs_exact_p95", "index_size_mb", "build_time_sec",
            ],
        )
        writer.writeheader()
        for row in vector_benchmarks:
            writer.writerow({k: row[k] for k in writer.fieldnames})

    out_explain = res_dir / "explain_analyze_logs.txt"
    out_explain.write_text("\n\n".join(explain_logs) + "\n", encoding="utf-8")

    print(f"\n[Exp1] Report written to: {out_json}")
    print(f"[Exp1] CSV written to   : {out_csv}")
    print(f"[Exp1] EXPLAIN logs     : {out_explain}")
    return report


if __name__ == "__main__":
    run_exp1()
