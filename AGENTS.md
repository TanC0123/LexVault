# AGENTS.md — LexVault 项目速查与工程红线

## 1. 一句话定位
**LexVault** 是《数据库应用系统课程设计》旗舰项目（校企题 #47）：面向律师事务所的智能案件协作、合规台账与法律 RAG 审理系统，基于 PostgreSQL 17 多模一体化引擎与内核级 RLS 法律防火墙。

## 2. 怎么跑起来（已验证入口）
```bash
# 0. （Windows + WSL2 推荐）一键启动全栈：双击根目录 `一键启动LexVault.bat`（自动双端检测 8080 切 18080、`setsid` 后台拉起、绕过本地代理体检并打开 `http://127.0.0.1:5173`；停止双击 `一键停止LexVault.bat`）

# 1. 启动 PostgreSQL 17 (pgvector 0.8.7, 5432, shm_size: 2gb) + Redis 7 (16379)
docker compose -f infra/docker-compose.yml up -d --wait

# 2. 全量迁移（V001~V008）与金标准种子数据（S001，密码 LexVault@2026）；首次执行 cd services/ai-python && uv venv && uv pip install -e '.[dev]'
services/ai-python/.venv/bin/python database/scripts/migrate.py --reset --seed

# 2b. （可选）Sprint 5 海量灌库（1万案/8万+财务/20万向量/50万日志）与 4 组实验
services/ai-python/.venv/bin/python benchmarks/seed_scale_data.py
services/ai-python/.venv/bin/python benchmarks/exp1_scale_index_perf.py
services/ai-python/.venv/bin/python benchmarks/eval_rag.py --no-seed
services/ai-python/.venv/bin/python benchmarks/exp3_concurrency_stress.py
services/ai-python/.venv/bin/python benchmarks/exp4_rls_redblue_replay.py

# 3. DB 内核 10 项测试 & 无锁刷新物化视图 KPI & 导出数据字典
services/ai-python/.venv/bin/pytest database/tests/test_db_kernel.py -v
services/ai-python/.venv/bin/python database/scripts/refresh_kpi_mv.py
services/ai-python/.venv/bin/python database/scripts/export_data_dictionary.py --out docs/05_数据库数据字典_自动导出.md

# 4. Java 核心服务（8080，OpenAPI: /swagger-ui.html；8080 被占可加 --server.port=18080）
cd services/core-java && mvn test -B
cd services/core-java && mvn spring-boot:run

# 5. Python AI 引擎（8000，OpenAPI: /docs）
services/ai-python/.venv/bin/pytest services/ai-python/tests/test_ai_service.py -v
cd services/ai-python && .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000

# 6. React + TS 前端工作台（5173，首次 pnpm install；若 Java 用 18080 传 VITE_JAVA_API_TARGET=http://127.0.0.1:18080）
cd frontend && pnpm run dev
```

## 3. 技术栈基线
- **DB & Cache**：PostgreSQL 17 (`pgvector` **1024 维 `BAAI/bge-m3`**, `pg_trgm`, `btree_gist`, `RLS`, 按月 Range 分区, PL/pgSQL, 无锁物化视图) + Redis 7（宿主机 `16379`）
- **Services**：`services/core-java`（Spring Boot 3.4 + MyBatis + JDK 21，8080）、`services/ai-python`（FastAPI + `psycopg3` + `jieba` + `PyMuPDF`/`python-docx`，8000）
- **Frontend**：`frontend/`（React 19 + TS 5.9 + Vite 6 + Tailwind v4 + `@xyflow/react` + `ECharts 5`，5173）

## 4. 不可违背的工程红线
- `infra/docker-compose.yml`：仅用命名卷（禁配 Windows UNC 路径挂载），PG 保留 `shm_size: 2gb` 支撑并行 HNSW 构建。
- `database/migrations/V001~V008`：唯一权威 Schema 源；严禁手改库表，变更必须新增 `V00X__*.sql`。
- **RLS 安全铁律**：业务服务仅连非特权账号 `lexvault_app`（`NOSUPERUSER NOBYPASSRLS`），且必须在事务内 `set_config('app.current_*', val, true)`（等价 `SET LOCAL`），禁止会话级 `SET`。
- **双服务写边界**：Java 是核心业务表唯一写源；Python AI 仅写 `document_chunks`、`ai_agent_checkpoints`、`ai_action_proposals`、`audit_trace_logs`（及异步 Worker 回写 `document_versions.index_status` / `outbox_events.status` 状态位）。
- **账务不可变**：`payment_ledger` 禁 `UPDATE`/`DELETE`（权限 + 触发器双拦截），错账走 `sp_reverse_payment()` 红冲。
- **交接纪律**：每个 Sprint 结束落盘 `docs/sprints/Sprint_0X_交付与交接文档.md` 并同步主索引。

## 5. 当前状态与交付基线（截至 2026-12-23 · `v1.0-defense` + 交付同步）
- **已完成（Sprint 1~6 全绿结项 + 官方模板报告 + 一键答辩包）**：
  - **Sprint 1~5**：22 表内核与 RLS、Java 核心服务、Python AI/Worker/时态 RAG/HITL、React 五大工作台与 `Engine X-Ray`、84 万满载灌库、`V008` 调优（`hybrid_legal_search` 217x / 50 万审计 228x）及 4 组量化实验均已验收（详见 `docs/sprints/Sprint_01~05_交付与交接文档.md`）。
  - **正式提交与答辩交付**：官方 2026 模板实验报告（`数据库应用系统课设报告_谭超_241210400309_LexVault.docx`）、根目录 2 份主力零外网离线 HTML（`LexVault_答辩逐字演讲稿_界面演示与代码报告同步分镜.html`、`LexVault_甲方小白全视角_从表层界面到底层逻辑与X-Ray读图手册.html`，其余 3 份归档于 `docs/delivery/html_guides/`）、已加固的一键启停脚本（`一键启动LexVault.bat` / `一键停止LexVault.bat`，CRLF + `setsid` + WSL 8080 探测 + 代理绕过 + `127.0.0.1:5173`），以及 Sprint 6 归档套件（14 页 PPT `docs/delivery/LexVault_答辩.pptx`、STAR 简历、1080P 兜底视频、`demo_preflight.py` 与技术说明书归档版 `docs/delivery/LexVault_数据库应用系统课程设计说明书.{md,docx}`）。
