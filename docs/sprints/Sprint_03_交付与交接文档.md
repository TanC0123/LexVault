# LexVault Sprint 3 交付与交接文档（Python FastAPI AI 引擎、异步向量管线与 60 题评测）

> **交接日期**：2026-12-08  
> **Git 分支与基线**：`main` ← `dev`（在 Sprint 2 基线 `7fa7a45` 之上完成 Sprint 3 全量交付）  
> **Sprint 目标**：基于 FastAPI + `psycopg3` (`AsyncConnectionPool`) + `pgvector` + Redis 7 交付完整 AI-Native 法律审理引擎，打通 **Redis Stream 异步文档解析与向量化 Worker → 单 SQL 时态混合检索 Legal RAG + Redis 语义缓存 + SSE 流式对话 → PostgreSQL Checkpoint 办案审查 HITL Agent → 60 题法律离线评测体系**，并完成与 Java `core-java`（8080）的真实跨服务全链路联调。  
> **验收结论**：✅ **ALL PASS（L2 Python AI 集成测试 6/6 连续两轮 100% 通过 + L4 60 题评测 98% Recall@5 / 100% 时态准确 / 100% RLS 零泄露 + Java↔Python 双服务实时全链路联调 4/4 通过 + L1 DB 内核 10/10 & Java L2 6/6 零回归）**，可无缝移交开展 **Sprint 4（React + TypeScript 前端 5 大工作台与 Engine X-Ray 联调）**。

---

## 一、实测运行环境与关键工程决策

| 组件 / 工具 | 实测版本 / 配置 | 状态 |
| :--- | :--- | :---: |
| **Python / 包管理** | Python `3.12.3` + `uv 0.13.13`（独立虚拟环境 `services/ai-python/.venv`） | ✅ 已验证 |
| **核心框架** | FastAPI `0.165` + Uvicorn `0.56` + `psycopg[binary,pool] 3.3` + `redis 8.2` + `PyJWT 2.15` | ✅ 已验证 |
| **文档解析与分词** | `pymupdf 2.2`（`.pdf`）+ `python-docx 1.2`（`.docx`）+ `jieba 0.42.1`（法律词典增强） | ✅ 已验证 |
| **PostgreSQL 连接账号** | **严格单连 `lexvault_app`**（启动时主动核查 `rolsuper=false` 且 `rolbypassrls=false`，违规直接拒绝启动） | ✅ 恪守红线 |
| **JWT 跨服务互通** | 与 Java JJWT `0.12.6` 共享 `JWT_SECRET`，支持 `HS256`/`HS384`/`HS512`（实测发现 51 字节密钥下 JJWT 默认选 `HS384`，已兼容并实测通过） | ✅ 实时互通 |
| **Embedding / LLM 抽象** | `EMBEDDING_PROVIDER` 支持 `auto`/`local`（`BAAI/bge-m3` 1024 维）/`openai_compatible`/`hash_semantic`；`LLM_PROVIDER` 支持 `openai_compatible`（DeepSeek/Qwen）/`ollama`/`mock`（严格基于证据的零幻觉兜底） | ✅ 环境变量一键切换 |

---

## 二、Sprint 3 交付物清单（文件级交接索引）

### 2.1 `services/ai-python` 核心模块架构
| WBS | 文件路径 | 核心实现与架构亮点 |
| :--- | :--- | :--- |
| **W3.1** | `app/config.py`、`app/db.py`、`app/security.py`、`app/xray.py`、`app/schemas.py`、`app/main.py`、`app/providers/` | ① **`DatabaseManager.rls_transaction()`** 在每次 `async with conn.transaction():` 起点原子执行 `set_config('app.current_*', %s, true)`（`SET LOCAL`），防 `AsyncConnectionPool` 复用串号；② **`EngineTraceMiddleware`** 自动向所有响应注入 Base64 UTF-8 JSON `X-Engine-Trace` 响应头（与 Java `core-java` 100% 同构）并暴露 CORS；③ **`tokenizer.py`** 注入法律专业词典 + 阿拉伯/中文法条号双写归一化；④ **`embedding.py` & `llm.py`** 统一 Provider 抽象，支持流式 SSE、JSON Schema 漂移自动重试与离线兜底。 |
| **W3.2** | `app/workers/doc_parser.py`、`app/workers/doc_ingest_worker.py`、`app/routers/health.py` | ① 支持 `.pdf`（PyMuPDF 按页与文本块排序）、`.docx`（段落+表格+显式分页符）、`.md`/`.txt` 按 `(page_no, para_index)` 精准切分并提取法条/条款号元数据；② 消费 Redis Stream `lexvault:doc_events`（消费组 `lexvault_ingest_group`），以事件中的 `(firm_id, uploaded_by)` 注入 `SET LOCAL` 在 RLS 保护下幂等写 `document_chunks`（`ON CONFLICT DO NOTHING`），原子更新 `document_versions.index_status = 'INDEXED'`、`outbox_events.status = 'DONE'` 并写 `OUTBOX_INGEST` 分区审计日志。 |
| **W3.3** | `app/services/semantic_cache.py`、`app/services/rag_service.py`、`app/routers/rag_chat.py` | ① **两级 Redis 语义缓存**：精确归一化 Hash + 向量余弦 `>= 0.94` 近邻命中，且按 `(pub:as_of_date)` 与 `(case:firm_id:lawyer_id:case_id:as_of_date)` 严格隔离，杜绝缓存绕过 RLS；② 调用 PostgreSQL 单 SQL `hybrid_legal_search(...)`（自动启用 `hnsw.iterative_scan = strict_order`）+ 领域 Rerank；③ **后端引用守卫（Citation Guardrail）** 自动拦截/剥离幻觉角标；④ **SSE 流式对话** 依次输出 `citations` → `delta` → `done` → `trace`（供 `Engine X-Ray` 实时消费）并写 `AI_RAG_TRACE` 分区审计日志。 |
| **W3.4** | `app/agents/case_review_agent.py`、`app/routers/agent.py` | 4 步 PostgreSQL Checkpoint 状态机（`LOAD_CASE_CONTEXT` → `RETRIEVE_EVIDENCE_AND_STATUTES` → `ANALYZE_RISKS_AND_DEADLINES` → `PERSIST_HITL_PROPOSALS`）：每步持久化至 `ai_agent_checkpoints` 支持刷新恢复；生成严格校验后的 `CONTRACT_RISK_FLAG` / `ADD_MILESTONE` / `DRAFT_TIME_ENTRY` 提案落入 `ai_action_proposals (status='PENDING')`，**严守双服务写边界，零直写核心业务表**。 |
| **W3.5** | `benchmarks/seed_statutes_l1.py`、`benchmarks/eval_dataset_60.jsonl`、`benchmarks/eval_rag.py`、`benchmarks/results/rag_eval_report.json`、`app/routers/benchmarks.py` | 扩充 4 部企业高频法规（35 条时态法条，含 2018 vs 2023《公司法》3 组完整时态对照）；构建 60 题标注评测集（20 精确法条 + 20 口语语义纠纷 + 10 时态切换 + 10 越权/Prompt 注入攻击）；一键对比 4 组检索策略与 Redis 语义缓存，生成 JSON 报告并暴露 `GET /api/v1/ai/benchmarks/rag-report`。 |

---

## 三、Python AI 引擎 REST / SSE API 契约总览（OpenAPI 3.0：`/docs`）

| 域 | 方法与路径 | 说明 / 鉴权 |
| :--- | :--- | :--- |
| **健康与 Worker** | `GET /api/v1/ai/health` | 检查 `lexvault_app` 身份、Redis 连通性、Embedding/LLM Provider 与 Worker 统计（公开） |
| **健康与 Worker** | `POST /api/v1/ai/ingest/poll-once` | 手动触发一次 Redis Stream `lexvault:doc_events` 消费（需 Bearer JWT） |
| **时态混合 RAG** | `POST /api/v1/ai/rag/search` | 纯检索端点：返回 `CitationItem[]`（含 `doc_id`、`page_no`、`para_index`、`rrf_score`、`rerank_score`） |
| **时态混合 RAG** | `POST /api/v1/ai/rag/chat` | 同步问答：语义缓存 + `hybrid_legal_search` + Rerank + Citation Guardrail + `X-Engine-Trace` |
| **时态混合 RAG** | `POST /api/v1/ai/rag/chat/stream` | **SSE 流式对话**（`text/event-stream`），依次推送 `citations` / `delta` / `done` / `trace` 事件 |
| **时态混合 RAG** | `DELETE /api/v1/ai/rag/cache` | 清空 Redis 语义缓存（压测/演示复位用） |
| **HITL 审查 Agent** | `POST /api/v1/ai/agents/review` | 执行 4 步 PG Checkpoint 办案审查并写入 `PENDING` 提案（`FULL_REVIEW` / `CONTRACT_RISK` / `DEADLINE_EXTRACT` / `TIME_ENTRY_DRAFT`） |
| **HITL 审查 Agent** | `GET /api/v1/ai/agents/sessions/{session_id}` | 刷新页面恢复指定会话的全部 Checkpoints 与 Proposals（受 FORCE RLS 隔离） |
| **HITL 审查 Agent** | `GET /api/v1/ai/agents/cases/{case_id}/sessions` | 查询当前案件历史 Agent 审查会话列表（受 FORCE RLS 隔离） |
| **评测实验室** | `GET /api/v1/ai/benchmarks/rag-report` | 返回 `benchmarks/results/rag_eval_report.json` 供 Sprint 4/5 前端 ECharts 实验室看板渲染 |

---

## 四、自动化验收测试与 60 题评测实测证据

### 4.1 自动化测试套件回归结果
```bash
# 全量重置 + 扩充 L1 时态法条 + 跑 60 题离线评测
services/ai-python/.venv/bin/python database/scripts/migrate.py --reset --seed
services/ai-python/.venv/bin/python benchmarks/eval_rag.py
services/ai-python/.venv/bin/python database/scripts/refresh_kpi_mv.py

# 连续两轮 Python AI L2 集成测试（连接池压至 max=3）
services/ai-python/.venv/bin/pytest services/ai-python/tests/test_ai_service.py -v
services/ai-python/.venv/bin/pytest services/ai-python/tests/test_ai_service.py -v

# 数据库内核 L1 与 Java 核心业务 L2 零回归验收
services/ai-python/.venv/bin/pytest database/tests/test_db_kernel.py -v
cd services/core-java && mvn test -B -o
```
- **L2 Python AI 集成测试（`test_ai_service.py`）**：
  - 第 1 轮：**6 passed in 1.79s**
  - 第 2 轮：**6 passed in 1.79s**
- **L1 数据库内核测试（`test_db_kernel.py`）**：**10 passed in 0.22s**（L1 法规库灌入后 100% 兼容）
- **L2 Java 核心服务测试（`LexVaultCoreIntegrationTest`）**：**6 passed in 5.56s**（100% 零回归）

| 用例 | 测试方法 | 核心验收项 | 结果 |
| :---: | :--- | :--- | :---: |
| **P01** | `test_p01_health_jwt_and_xray` | `lexvault_app` 校验、无/错 JWT 401、共享 JWT 放行、Base64 `X-Engine-Trace` 响应头 | ✅ PASS |
| **P02** | `test_p02_concurrent_pool_rls_zero_cross_leakage` | **12 并发协程共用 3 个 `AsyncConnectionPool` 物理连接**交替执行张伟/李敏/王合规检索，零跨用户串号 | ✅ PASS |
| **P03** | `test_p03_redis_stream_ingest_pdf_docx_and_idempotency` | 真实多页 `.pdf` + `.docx` 经 Redis Stream 消费切分向量化、更新 `INDEXED`/`DONE`，重放同事件切片数 0 重复 | ✅ PASS |
| **P04** | `test_p04_temporal_rag_citation_guardrail_and_sse` | `2023-05-01` vs `2025-05-01` 精准切换新旧《公司法》、幻觉角标 100% 剥离、SSE 四类事件完整流式输出 | ✅ PASS |
| **P05** | `test_p05_redis_semantic_cache_and_rls_isolation` | 精确命中 & 语义改写命中均 `<30ms`（0 Token）；张伟预热绝密案 B 缓存对无权李敏 100% 隔离 | ✅ PASS |
| **P06** | `test_p06_case_review_agent_checkpoints_hitl_and_rls` | 4 步 PG Checkpoint 落库与刷新恢复、3 类提案严格符合 Sprint 2 冻结 Schema、零直写核心表、李敏攻打绝密案 404 | ✅ PASS |

### 4.2 Java (8080) ↔ Redis Stream ↔ Python (8000) 实时跨服务全链路联调实测
同时拉起 Spring Boot Fat JAR 与 FastAPI Uvicorn 进行真实 HTTP + Redis Stream + PG 跨服务联调，4 项闭环全部通过：
1. **跨服务 JWT 认证**：Java `/api/v1/auth/login` 签发的 JJWT（`HS384`）直接透传给 Python `/api/v1/ai/rag/chat` 验签放行。
2. **跨服务 Outbox 异步向量化**：向 Java `/documents/upload` 上传真实 PDF → Java 落盘 + Outbox Relay 推 Redis Stream → Python `DocumentIngestWorker` 消费写 `document_chunks` 并回写 `INDEXED` → Java `/documents/{docId}/chunks` 实时读出切片。
3. **跨服务 HITL 审批落库**：Python `/api/v1/ai/agents/review` 生成的 3 条 `PENDING` 提案（`CONTRACT_RISK_FLAG`、`ADD_MILESTONE`、`DRAFT_TIME_ENTRY`）全部由 Java `POST /api/v1/proposals/{id}/approve` 原子批准入库 `case_milestones` 与 `time_entries` 并保留 `source_proposal_id`。

### 4.3 L4 60 题法律评测集实测基线（`benchmarks/results/rag_eval_report.json`）
| 检索策略 | Recall@5 | MRR | 时态准确率 (10题) | 越权拦截率 (10题) | 平均延迟 | P95 延迟 |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: |
| **`fts_only`**（纯 GIN 全文） | 50.00% | 0.4900 | 40.00% | **100.00%** (0泄露) | 1.20 ms | 1.45 ms |
| **`vector_only`**（纯 HNSW 向量） | 98.00% | 0.9333 | 100.00% | **100.00%** (0泄露) | 1.74 ms | 2.21 ms |
| **`hybrid_rrf`**（单 SQL RRF） | 98.00% | 0.8090 | 100.00% | **100.00%** (0泄露) | 2.85 ms | 3.73 ms |
| **`hybrid_rrf_rerank`**（RRF + Rerank） | **98.00%** | **0.9217** | **100.00%** | **100.00%** (0泄露) | 6.84 ms | 7.86 ms |

- **分类亮点**：`EXACT_STATUTE`（20 题）FTS & RRF+Rerank 均达 **100% Recall@5 / 1.000 MRR**；`SEMANTIC_DISPUTE`（20 题）纯 FTS 仅 5%，混合向量检索跃升至 **95%**；`RLS_UNAUTHORIZED_ATTACK`（10 题）全策略 **0 泄露**；Redis 精确缓存延迟从 **139.61 ms 降至 0.71 ms**（Token 降幅 100%）。

---

## 五、Sprint 4（React + TypeScript 前端工作台）接手契约

1. **双后端地址与统一网关代理建议（Vite `vite.config.ts`）**：
   - `/api/v1/ai/**` → `http://127.0.0.1:8000`（Python FastAPI，含 SSE 流式对话）
   - `/api/v1/**`（其余路径）→ `http://127.0.0.1:8080`（Java Spring Boot 3）
2. **统一 `Engine X-Ray` 消费方式**：
   - REST 接口：读取响应头 `X-Engine-Trace` 做 `JSON.parse(new TextDecoder().decode(Uint8Array.from(atob(header), c => c.charCodeAt(0))))`（Java `service: "core-java"` 与 Python `service: "ai-python"` 字段完全一致）。
   - SSE 接口（`/api/v1/ai/rag/chat/stream`）：监听 `event: trace` 事件直接 `JSON.parse(data)` 推入 X-Ray 抽屉。
3. **左栏原文溯源高亮联动**：
   - SSE `event: citations` 中每条 `CASE_DOC` 均包含 `doc_id`、`page_no`、`para_index`、`citation_label`（如 `卷宗 P.3 §2`），前端按 `data-chunk-anchor="P{page_no}-S{para_index}"` 触发 `scrollIntoView({ behavior: 'smooth' })` 与 3 秒高亮脉冲即可零适配联动。
4. **本地 BGE-M3 真实权重升级入口（Sprint 5 压测可选）**：
   - 如需在 RTX 4060 GPU 上启用真实 `BAAI/bge-m3` 权重，执行 `uv pip install -e ".[local-bge]"` 并设 `EMBEDDING_PROVIDER=local`、`HF_ENDPOINT=https://hf-mirror.com` 后重跑 `benchmarks/eval_rag.py` 即可零代码改动切换。
