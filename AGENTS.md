# AGENTS.md — LexVault 项目速查与工程红线

## 1. 一句话定位
**LexVault** 是《数据库应用系统课程设计》旗舰项目（依托校企题 #47）：面向律师事务所的智能案件协作、合规台账与法律 RAG 审理系统，核心建立在 PostgreSQL 17 多模一体化引擎与内核级 RLS 法律防火墙之上。

## 2. 怎么跑起来（已验证入口）
```bash
# 1. 启动 PostgreSQL 17 (pgvector 0.8.7, 端口 5432) + Redis 7 (端口 16379，避开 WSL 本机 6379)
docker compose -f infra/docker-compose.yml up -d --wait

# 2. 跨平台全量迁移（V001~V008）与金标准种子数据（S001，演示密码 LexVault@2026）
#    注：WSL 统一使用 services/ai-python/.venv（首次执行 cd services/ai-python && uv venv && uv pip install -e '.[dev]'）
services/ai-python/.venv/bin/python database/scripts/migrate.py --reset --seed

# 2b. （可选）一键灌入 Sprint 5 企业级海量数据（1万案件 / 8万财务 / 20万向量 / 50万分区日志）与重跑 4 组实验
services/ai-python/.venv/bin/python benchmarks/seed_scale_data.py
services/ai-python/.venv/bin/python benchmarks/exp1_scale_index_perf.py
services/ai-python/.venv/bin/python benchmarks/eval_rag.py --no-seed
services/ai-python/.venv/bin/python benchmarks/exp3_concurrency_stress.py
services/ai-python/.venv/bin/python benchmarks/exp4_rls_redblue_replay.py

# 3. 运行 10 项数据库内核验收测试 & 无锁刷新物化视图 KPI
services/ai-python/.venv/bin/pytest database/tests/test_db_kernel.py -v
services/ai-python/.venv/bin/python database/scripts/refresh_kpi_mv.py

# 4. 运行 Java 核心业务服务 L2 集成测试 / 启动服务（端口 8080，OpenAPI: /swagger-ui.html）
cd services/core-java && mvn test -B
cd services/core-java && mvn spring-boot:run

# 5. 运行 Python AI 引擎 L2 集成测试、60 题 RAG 评测与启动服务（端口 8000，OpenAPI: /docs）
services/ai-python/.venv/bin/python benchmarks/eval_rag.py
services/ai-python/.venv/bin/pytest services/ai-python/tests/test_ai_service.py -v
cd services/ai-python && .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000

# 6. 启动 React + TypeScript 前端五大工作台（端口 5173，首次执行 cd frontend && pnpm install）
#    注：若 WSL 本机 8080 被占用，可启动 Java 时加 --server.port=18080 并传 VITE_JAVA_API_TARGET=http://127.0.0.1:18080
cd frontend && pnpm run dev

# 7. 变更表结构后同步导出零误差数据字典
services/ai-python/.venv/bin/python database/scripts/export_data_dictionary.py --out docs/05_数据库数据字典_自动导出.md
```

## 3. 技术栈基线
- **DB & Cache**：PostgreSQL 17 (`pgvector` **1024 维 `BAAI/bge-m3`**, `pg_trgm`, `btree_gist`, `RLS`, 按月 Range 分区, PL/pgSQL, 无锁物化视图) + Redis 7（宿主机端口 `16379`）
- **Services**：
  - `services/core-java`（✅ **Sprint 2 已交付**：Spring Boot 3.4 + MyBatis 原生 SQL + JDK 21，端口 8080）
  - `services/ai-python`（✅ **Sprint 3 已交付**：FastAPI + `psycopg3` + `jieba` + `PyMuPDF`/`python-docx` + 1024 维 Embedding/LLM Provider 抽象 + 60 题评测，端口 8000）
- **Frontend**：
  - `frontend/`（✅ **Sprint 4 已交付 · Feature Freeze**：React 19 + TypeScript 5.9 + Vite 6 + Tailwind v4 + `@xyflow/react` + `ECharts 5`，端口 5173）

## 4. 目录结构与不可违背的工程红线
- `infra/docker-compose.yml`：仅使用命名卷（禁配 Windows UNC 路径挂载）。
- `database/migrations/V001~V008`：唯一权威 Schema 源；严禁手改库表，变更必须新增 `V00X__*.sql`。
- **RLS 安全铁律**：业务服务必须连接非特权账号 `lexvault_app`（禁 `SUPERUSER`/`BYPASSRLS`），且必须在事务内用 `set_config('app.current_*', val, true)`（等价 `SET LOCAL`），禁止会话级 `SET` 防连接池串号。
- **双服务写边界**：Java 是核心业务表唯一写源；Python AI 只能写 `document_chunks`、`ai_agent_checkpoints`、`ai_action_proposals`、`audit_trace_logs`，严禁 AI 裸写案件/日程/账务表。
- **账务不可变**：`payment_ledger` 禁止 `UPDATE`/`DELETE`（权限 + 触发器双层拦截），错账一律走 `sp_reverse_payment()` 红冲。
- **交接纪律**：每个 Sprint 结束必须在 `docs/sprints/Sprint_0X_交付与交接文档.md` 落盘实测结果与交接清单。

## 5. 当前状态与下一步（截至 2026-12-08）
- **已完成**：
  - **Sprint 1**：22 张表 DDL、RLS、5 大存储过程/检索函数、数据字典自动导出、10/10 内核测试通过（详见 `docs/sprints/Sprint_01_交付与交接文档.md`）。
  - **Sprint 2**：Git `main`/`dev` 基线、`services/core-java`（58 个源文件，`RlsDataSourceTransactionManager` 事务级 `SET LOCAL`、JWT + BCrypt/Demo 切号、客户图谱 + 冲突锁 + 并发抢单、多版本文书上传 + Redis Stream Outbox Relay、红蓝探针、红冲财务 + 物化视图 KPI、HITL 审批引擎）、6/6 L2 集成测试连续两轮通过（详见 `docs/sprints/Sprint_02_交付与交接文档.md`）。
  - **Sprint 3**：`services/ai-python`（FastAPI + `psycopg3` 连接池 `SET LOCAL` RLS、Java JJWT 互通、Redis Stream 异步文档解析向量化 Worker、时态混合检索 Legal RAG + Redis 语义缓存 + Citation Guardrail + SSE、4 步 PG Checkpoint 办案审查 HITL Agent）、`benchmarks/` 60 题法律评测集与 L1 时态法规库；L2 6/6 连续两轮通过 + Java↔Python 实时跨服务全链路联调通过 + L4 60 题评测 98% Recall@5 / 100% 时态准确 / 100% RLS 拦截（详见 `docs/sprints/Sprint_03_交付与交接文档.md`）。
  - **Sprint 4（⭐ Feature Freeze）**：`frontend/`（React 19 + TS + Vite 6 + Tailwind v4 + React Flow + ECharts 5，五大工作台与全局 `Engine X-Ray` 实时遥测抽屉）；`tsc -b && vite build` 零错误 + 真实浏览器全链路 7/7 E2E 验收零报错通过（详见 `docs/sprints/Sprint_04_交付与交接文档.md`）。
  - **Sprint 5（✅ 海量压测与性能调优已交付）**：完成三层海量灌库（5,009 客户 / 12,003 股权边含 10 环路 / 10,002 案件 / 80,002+ 工时财务流水 / 200,002 1024 维 `BINARY COPY` 向量 / 500,002 跨 12 月分区日志，84.76s 0 错账）；落地 **`V008__sprint5_scale_perf_tuning.sql`**（`hybrid_legal_search` 844.7ms → 3.89ms 217x 加速；50 万审计 Top-40 61.14ms → 0.27ms 228x 加速；Docker `shm_size: 2gb` 并行建 HNSW 41.25s）；完成全部 4 组硬核量化实验（HNSW `ef_search=64` P95 5.91ms / 96.7x 加速、分区裁剪 I/O -91.21%、20 万库 60 题 RAG Recall@5 98% / MRR 0.9217、100 并发咨询锁/行锁 0 脏数据、95 次 RLS 红蓝探测 0 泄露）并全量接入前端模块 5 实验室 ECharts 看板，满载库 L1 10/10 + L2 12/12 + 浏览器 E2E 零报错通过（详见 `docs/sprints/Sprint_05_交付与交接文档.md`）。
- **下一步**：启动 **Sprint 6**（按 `docs/02_企业级开发排期与里程碑规划.md` 撰写《数据库应用系统课程设计说明书》、制作 12~15 页答辩 PPT、准备 8 分钟演示剧本与兜底录屏并打 `v1.0-defense` Tag）。
