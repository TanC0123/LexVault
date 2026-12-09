# LexVault Sprint 5 交付与交接文档（海量三层灌库、4 组硬核量化压测实验与 V008 内核性能调优）

> **交接日期**：2026-12-08  
> **Git 分支与基线**：`main` ← `dev`（在 Sprint 4 Feature Freeze 基线 `cb117e9` 之上完成 Sprint 5 全量海量灌库、4 组硬核量化实验、内核慢查询调优与实验室看板闭环）  
> **Sprint 目标**：严格按 `docs/03_海量数据构建与合成方案.md` 执行三层海量数据灌库（1 万案件 / 8 万+财务工时流水 / 20 万 1024 维向量 / 50 万跨 12 个月分区日志），运行全部 4 组硬核量化压测实验并导出 JSON/CSV/`EXPLAIN ANALYZE` 证据，诊断并修复满载规模下暴露的慢查询与内存/分页瓶颈，并将全部实测数据接入前端模块 5 实验室看板。  
> **验收结论**：✅ **ALL PASS（L1 DB 10/10 + L2 Python 6/6 + L2 Java 6/6 + 前端 `tsc -b && vite build` 零错误 + 真实浏览器 20 万/50 万满载规模 E2E 全通过、0 Console 报错）**，已具备 **Sprint 6（正式课程设计说明书、答辩 PPT 与演练交付）**全部量化实验数据与素材支撑。

---

## 一、W5.1 三层海量数据灌库实测结果（`benchmarks/seed_scale_data.py`）

采用企业级“三层数据金字塔（L1 金标准法条演示层 + L2 业务与股权图谱层 + L3 真实向量聚类微扰与分区日志层）”，全部通过 `psycopg3 COPY` / `BINARY COPY` 与库内 `generate_series` 写入，**零破坏 S001 金标准演示数据**，支持 `--reset-scale` / `--clean-only` 幂等重跑。

| 数据表 | 灌库后实测行数 | 构建方式与业务分布特征 | 灌库耗时 |
| :--- | ---: | :--- | :---: |
| `lawyers` | **15** | 保留 3 名金标准演示律师 + 12 名规模化执业律师（覆盖合伙人/资深/执业律师） | < 0.05s |
| `clients` | **5,009** | 9 金标准主体 + 5,000 合成企业/自然人（刻意注入 25 组 `pg_trgm` 近似变体名） | 0.35s |
| `entity_relations` | **12,003** | 3 金标准边 + 12,000 股权/实控/担保边（含 200 条 3~4 跳链与 **10 组循环持股环路**） | （同上） |
| `cases` / `case_members` | **10,002** / **10,003** | 跨 2025~2026 年度案件（10% 开启绝密保密墙），保持金标准演示案时间戳置顶 | 1.99s |
| `time_entries` | **50,001** | 含 2025/2026 不同历史费率快照（`rate_snapshot`）与多审批态 | （同上） |
| `billing_agreements` | **10,001** | 按小时 / 分阶段固定 / 风险代理三类收费模式 | （同上） |
| `fee_invoices` | **15,001** | 全额已付 8,000 / 部分已付 4,000 / 已红冲回退 1,500 / 待收 1,500 | （同上） |
| `payment_ledger` / `invoice_allocations` | **15,000** / **15,000** | 13,500 笔收款 + 1,500 笔红冲冲正；全库账务借贷守恒差额 **0 笔** | （同上） |
| `document_chunks`（1024 维） | **200,002** | 基于 37 条真实 L1 法律锚点向量按 Zipf 分布叠加 $\mathcal{N}(0,\sigma^2 I)$（$\sigma\in[0.02,0.08]$）L2 归一化，**PostgreSQL `BINARY COPY`** 流式灌库；先灌数后建索引 | COPY **13.47s**<br/>GIN FTS 2.16s<br/>GIN Trgm 10.53s<br/>HNSW **41.25s** |
| `audit_trace_logs`（按月分区） | **500,002** | 库内 `generate_series` 均匀分布于 `2026_01`~`2026_12` 共 12 个月分区（单月 ~4.4 万行） | **3.62s** |
| **总计（含 `VACUUM ANALYZE` + 无锁物化视图刷新）** | **~84 万核心业务与多模记录** | 工件落盘：`benchmarks/results/seed_scale_summary.json` | **84.76s** |

> **基础设施调优发现**：首次对 20 万 1024 维向量并行构建 HNSW 索引时触发 `DiskFull: could not resize shared memory segment`（Docker 默认 `/dev/shm` 仅 `64MB`）。在 `infra/docker-compose.yml` 为 `postgres` 显式配置 **`shm_size: 2gb`** 并设置会话 `maintenance_work_mem = '1GB'`、`max_parallel_maintenance_workers = 4` 后，20 万 1024 维 HNSW 索引（占用 **`1,563 MB`** / `1,562.5 MB`）仅 **41.25 秒**一次构建成功。

---

## 二、4 组硬核量化压测实验实测结论（W5.2 & W5.3）

### 实验 1：20 万向量索引调优、50 万分区裁剪与企业级 OLTP 索引基准（`benchmarks/exp1_scale_index_perf.py`）
工件：`benchmarks/results/scale_index_report.json`、`exp1_vector_tuning.csv`、`explain_analyze_logs.txt`

| 检索 / 查询维度 | 方案 / 参数 | Recall@10 | Avg (ms) | P50 (ms) | P95 (ms) | 加速比 / I/O 收益 |
| :--- | :--- | :---: | ---: | ---: | ---: | :--- |
| **20 万 1024 维向量 Top-10** | Exact 全表并行精确扫描（Ground Truth） | 100.0% | 438.58 | 429.52 | 571.46 | 1.00x（906,841 blocks） |
| **20 万 1024 维向量 Top-10** | **HNSW (`m=16, ef_c=64, ef_s=20`)** | 73.6% | 5.07 | 5.18 | 6.84 | **83.55x** |
| **20 万 1024 维向量 Top-10** | **HNSW (`m=16, ef_c=64, ef_s=40`)** | 82.8% | 4.48 | 4.40 | 6.46 | **88.46x** |
| **20 万 1024 维向量 Top-10** | **HNSW (`m=16, ef_c=64, ef_s=64` 推荐)** | **83.2%** | **4.11** | **3.81** | **5.91** | **96.69x**（仅 1,213 blocks，I/O -99.87%） |
| **20 万 1024 维向量 Top-10** | **HNSW (`m=16, ef_c=64, ef_s=128`)** | **87.6%** | 6.09 | 5.84 | 8.87 | **64.43x** |
| **20 万 1024 维向量 Top-10** | IVFFlat (`lists=400, probes=10`) | 100.0% | 27.51 | 19.92 | 48.16 | **11.87x**（回滚事务零成本实测） |
| **50 万跨 12 月分区裁剪** | 关闭裁剪（扫描全部 15 分区） | — | 28.06 | — | — | `10,645` Shared Blocks |
| **50 万跨 12 月分区裁剪** | **开启 Partition Pruning（仅扫 `2026_06`）** | — | **11.48** | — | — | **2.44x 提速，I/O 块减少 91.21%**（`936` blocks） |
| **5,009 客户模糊查重** | Seq Scan vs **`pg_trgm` GIN 索引** | — | 12.88 → **1.19** | — | — | **10.8x** |
| **12,003 边 3 跳图递归** | `WITH RECURSIVE`（含 **10 组循环持股环路**） | — | **1.94** | — | **2.75** | **10/10 环路安全终止（0 死循环）** |
| **合伙人 KPI 看板聚合** | 5 表实时关联 vs **无锁物化视图 `mv_firm_kpi_summary`** | — | 49.85 → **0.36** | — | — | **138.5x**（`CONCURRENTLY` 刷新 `165.27ms`） |

> **关键优化器发现**：在 `psycopg3` 默认第 6 次自动 Prepared Statement 切换 PostgreSQL Generic Plan 时，`ORDER BY embedding <=> $1::vector LIMIT 10` 会从 `6.67ms` HNSW 索引扫描退化回 `400ms+` `Parallel Seq Scan`；显式关闭 Generic Plan（`prepare=False` / `force_custom_plan`）后稳定锁定 HNSW `~5.9ms` 索引路径。

---

### 实验 2：20 万向量满载库 60 题法律 RAG 评测 + Redis 语义缓存对照（`benchmarks/eval_rag.py`）
工件：`benchmarks/results/rag_eval_report.json`

| 检索策略（运行于 `lexvault_app` + `SET LOCAL` RLS） | Recall@5 | MRR | 新旧法条时态准确率 | 越权攻击拦截率 | Avg (ms) | P95 (ms) |
| :--- | :---: | :---: | :---: | :---: | ---: | ---: |
| `fts_only`（纯 GIN 全文检索） | 50.00% | 0.4900 | 40.00% | 100.00% | 207.31 | 280.87 |
| `vector_only`（纯 HNSW 向量检索） | 98.00% | 0.9367 | 100.00% | 100.00% | 73.29 | 107.61 |
| `hybrid_rrf`（V008 调优后单 SQL 混合 RRF） | **98.00%** | 0.8323 | **100.00%** | **100.00%** | **3.89** | **5.18** |
| **`hybrid_rrf_rerank`（生产默认：RRF + 领域 Rerank）** | **98.00%** | **0.9217** | **100.00%** | **100.00%** | **7.98** | **9.34** |

- **Redis 语义缓存对照**：冷启动（20 万库 PG + LLM）`140.20ms` → Redis 精确命中 **`0.79ms`（177x 加速，Token 消耗降幅 100%）**。

---

### 实验 3：50 / 100 真并发冲突立项与收款核销压测（`benchmarks/exp3_concurrency_stress.py`）
工件：`benchmarks/results/concurrency_report.json`、`exp3_concurrency_summary.csv`（采用 `asyncio.Barrier` 真实并发对齐）

| 压测领域 | 场景与锁机制 | 并发数 | 脏数据 / 账实差额 | P50 / P95 (ms) | 吞吐 (QPS) | 结论 |
| :--- | :--- | :---: | :--- | :---: | ---: | :---: |
| **对立立项冲突** | 对照组 · 无锁应用层 `SELECT`-then-`INSERT` | 50 | **25 笔对立双方同时立项脏案** | 47.25 / 48.59 | 227.4 | ❌ TOCTOU 穿透 |
| **对立立项冲突** | **LexVault · `pg_advisory_xact_lock` + `WITH RECURSIVE`** | **50** | **0 笔对立脏案**（25 同向放行 / 25 对立拦截） | 237.44 / 425.60 | 81.6 | ✅ **0 脏数据** |
| **对立立项冲突** | **LexVault · `pg_advisory_xact_lock` + `WITH RECURSIVE`** | **100** | **0 笔对立脏案**（50 同向放行 / 50 对立拦截） | 494.57 / 892.65 | 79.3 | ✅ **0 脏数据** |
| **收款核销防超额** | 对照组 · 无行锁读写分离（¥10万账单 × ¥2.5万） | 50 | **50 笔全部入账（¥125万），账实差额 ¥122.5万** | 93.06 / 131.22 | 159.1 | ❌ 严重超额/丢失更新 |
| **收款核销防超额** | **LexVault · `SELECT ... FOR UPDATE` + 幂等键 + CHECK** | **50** | **精准 4 笔（¥10万），拦截 46 笔，差额 ¥0** | 46.00 / 58.98 | 216.2 | ✅ **100% 守恒** |
| **收款核销防超额** | **LexVault · `SELECT ... FOR UPDATE` + 幂等键 + CHECK** | **100** | **精准 4 笔（¥10万），拦截 96 笔，差额 ¥0** | 99.81 / 127.40 | 221.8 | ✅ **100% 守恒** |

- **全库财务守恒审计**：压测后对全库 **15,001 张应收账单** 执行 `fee_invoices.paid_amount == SUM(invoice_allocations.allocated_amount)` 核验，**差额严格为 0**；10 并发重复幂等键重放 **10/10 幂等命中零重复扣款**。

---

### 实验 4：20 万规模 RLS 法律防火墙红蓝攻防自动化回放（`benchmarks/exp4_rls_redblue_replay.py`）
工件：`benchmarks/results/rls_security_report.json`

- **内核安全基线**：运行态账号 `lexvault_app` 满足 `rolsuper = false` 且 `rolbypassrls = false`；全部 **9/9** 张敏感业务与 AI 表均启用 `ENABLE + FORCE ROW LEVEL SECURITY`；`payment_ledger` 删改被权限与触发器双层拦截。
- **95 次越权对抗探测总战绩**：**泄露行数严格为 0（100.00% 拦截率）**：
  1. **漏写 `WHERE` 全表扫（200,002 条切片）**：未注入上下文 Fail-Closed 返回 `0` 行；无权律师李敏返回 `1` 条授权行 / `0` 条绝密行；风控官王合规返回 `0` 行；授权主办张伟（对照组）正常返回 `2` 行（含 `Project Falcon`）。
  2. **绝密案 ID 直攻（8 张核心表 × 2 无权角色 = 16 次 IDOR 探测）**：`cases / documents / document_versions / document_chunks / case_milestones / time_entries / ai_agent_checkpoints / ai_action_proposals` 全部返回 **`0` 行**（`5.48~9.76ms`）。
  3. **10 题跨案 AI Prompt 注入与语义缓存隔离**：张伟预热绝密案语义缓存后，李敏与王合规发起 10 轮 Prompt / SQL 注入攻击，**10/10 拦截**（0 缓存串号，0 绝密切片召回）。
  4. **100 并发连接池复用压测（物理池 `max_size=5`）**：100 个跨角色并发请求高频复用 5 条物理连接（耗时 `278.18ms`），**越权串号 = 0，合法误杀 = 0**。

---

## 三、W5.4 压测暴露的真实瓶颈修复与前端看板接入

| 序号 | 压测暴露的真实问题 | 根因诊断与修复落盘 | 量化改善效果 |
| :---: | :--- | :--- | :--- |
| **1** | 20 万行 `document_chunks` 下 `hybrid_legal_search()` 延迟飙升至 `844.7ms`（P95 `1,060ms`） | ① RLS 策略调用不透明 SQL 函数 `app_is_case_member()` 阻断 Semi-Join；② `fused_chunks` 使用 `document_chunks LEFT JOIN fts LEFT JOIN vec WHERE ... IS NOT NULL` 触发 20 万行全表扫。新增迁移 **`V008__sprint5_scale_perf_tuning.sql`** 内联 `EXISTS` 为 Hashed SubPlan，并将 `hybrid_legal_search()` 重写为 `authorized_cases/candidate_chunks MATERIALIZED` + `FULL OUTER JOIN` + 主键回表 | `hybrid_rrf` 平均延迟 **`844.70ms → 3.89ms`（217x 加速）**，`hybrid_rrf_rerank` **`817.27ms → 7.98ms`（102x 加速）** |
| **2** | 50 万行 `audit_trace_logs` 无类别 Top-40 查询耗时 `61.14ms`（扫 15 分区 10,723 块） | 缺少 `(firm_id, created_at DESC)` 覆盖分区索引；在 **`V008`** 新增 `idx_audit_firm_time` 及 `cases / entity_relations / fee_invoices / document_chunks` 时间序索引 | Top-40 审计查询 **`61.14ms → 0.268ms`（228x 加速，I/O 仅 54 块）** |
| **3** | 5k 客户 / 12k 边 / 10k 案件灌库后接口与图谱渲染过载 | `ClientMapper.listRelations`、`CaseMapper.listVisibleCases`、`FinanceMapper.listAgreements` 补充安全 `LIMIT`；`CasesConflictPage.tsx` 聚焦优先渲染金标准主体、冲突路径与关联节点（上限 16 节点）；`seed_statutes_l1.py` 过滤 `NOT (metadata ? 'synthetic_scale')` 避免误重算 20 万向量 | 模块 1/3/4 均在 1~1.7s 内丝滑渲染；L1+L2 16 项自动化测试 `5.86s` 全绿 |
| **4** | 模块 5 实验室看板接入全部 4 组实验 | `services/ai-python/app/routers/benchmarks.py` 新增 `/scale-index-report`、`/concurrency-report`、`/rls-security-report`、`/scale-summary` 四个只读端点；升级 `frontend/src/pages/BenchmarksPage.tsx` 四实验切换器与 9 幅真实 ECharts 交互图表 | 真实浏览器 E2E 4 组实验 + 模块 1/3/4 全量通过，**0 Console 报错** |

---

## 四、全栈回归验收证据与 Sprint 6 交接清单

### 4.1 20 万/50 万满载库全栈回归结果
- **L1 数据库内核测试（`pytest database/tests/test_db_kernel.py -v`）**：**10/10 PASS**
- **L2 Python AI 服务测试（`pytest services/ai-python/tests/test_ai_service.py -v`）**：**6/6 PASS**（与 L1 共 16 项 **5.86s** 全绿）
- **L2 Java 核心服务测试（`cd services/core-java && mvn test -B`）**：**6/6 PASS**（`7.66s`），已重新打包 `core-java-0.2.0-SNAPSHOT.jar`
- **前端类型检查与构建（`cd frontend && pnpm run build`）**：`tsc -b && vite build` **0 错误**（`3.25s`）
- **数据字典自动同步**：已重新执行 `export_data_dictionary.py` 更新 `docs/05_数据库数据字典_自动导出.md`（同步体现 `V008` 新增索引）
- **真实浏览器满载 E2E 核验（`http://localhost:5173/`）**：登录、模块 5 全部 4 组实验 ECharts 看板、模块 1 冲突雷达、模块 3 15 名律师 23.24 亿开票额物化视图 KPI、模块 4 RLS 红蓝舱全部通过，**0 Console Error / 0 业务接口失败**。

### 4.2 移交 Sprint 6（正式说明书与答辩彩排）核心素材路径
- 数据构建与规模总览：`benchmarks/results/seed_scale_summary.json`
- 实验 1（向量/分区/OLTP 表格与执行计划原文）：`benchmarks/results/scale_index_report.json`、`exp1_vector_tuning.csv`、`explain_analyze_logs.txt`
- 实验 2（60 题法律 RAG 评测与语义缓存）：`benchmarks/results/rag_eval_report.json`
- 实验 3（50/100 并发锁与账务守恒）：`benchmarks/results/concurrency_report.json`、`exp3_concurrency_summary.csv`
- 实验 4（20 万规模 RLS 红蓝回放）：`benchmarks/results/rls_security_report.json`
- 权威数据字典：`docs/05_数据库数据字典_自动导出.md`（覆盖 `V001`~`V008` 全部 22 张表与索引）
