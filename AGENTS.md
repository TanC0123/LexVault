# AGENTS.md — LexVault 项目速查与工程红线

## 1. 一句话定位
**LexVault** 是《数据库应用系统课程设计》旗舰项目（校企题 #47）：面向律师事务所的智能案件协作、合规台账与法律 RAG 审理系统，基于 PostgreSQL 17 多模一体化引擎与内核级 RLS 法律防火墙。

## 2. 怎么跑起来（已验证入口）
```bash
# 0. （Windows + WSL2 推荐）一键启动全栈：双击根目录 `一键启动LexVault.bat`（自动双端检测 8080 切 18080、`setsid` 后台拉起、绕过本地代理体检并打开 `http://127.0.0.1:5173`；停止双击 `一键停止LexVault.bat`）

# 1. 启动 PostgreSQL 17 (pgvector 0.8.7, 5432, shm_size: 2gb) + Redis 7 (16379)
docker compose -f infra/docker-compose.yml up -d --wait

# 2. 全量迁移（V001~V010）与金标准种子数据（S001，密码 LexVault@2026）；首次执行 cd services/ai-python && uv venv && uv pip install -e '.[dev]'
services/ai-python/.venv/bin/python database/scripts/migrate.py --reset --seed

# 2b. （可选）Sprint 5 海量灌库（1万案/8万+财务/20万向量/50万日志）与 4 组实验
services/ai-python/.venv/bin/python benchmarks/seed_scale_data.py
services/ai-python/.venv/bin/python benchmarks/exp1_scale_index_perf.py
services/ai-python/.venv/bin/python benchmarks/eval_rag.py --no-seed
services/ai-python/.venv/bin/python benchmarks/exp3_concurrency_stress.py
services/ai-python/.venv/bin/python benchmarks/exp4_rls_redblue_replay.py

# 3. DB 内核 11 项测试 & 无锁刷新物化视图 KPI & 导出数据字典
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

# 7. 全栈 QA 隔离测试（lexvault_staging + Redis DB 1 + 18081/18001/15173）与本地离线 CI/CD
bash infra/scripts/staging_env.sh init-db && bash infra/scripts/staging_env.sh up
NO_PROXY=127.0.0.1,localhost,::1 services/ai-python/.venv/bin/pytest tests_qa/api tests_qa/security tests_qa/ai_eval/test_rag_offline_gate.py tests_qa/e2e -v --alluredir=tests_qa/allure-results
bash infra/scripts/start_ci_wsl.sh && bash infra/scripts/deploy_lexvault_safe.sh status
```

## 3. 技术栈基线
- **DB & Cache**：PostgreSQL 17 (`pgvector` **1024 维**，接口对齐 `BAAI/bge-m3`、默认 CPU 确定性投影 `hash_semantic_1024`, `pg_trgm`, `btree_gist`, `FORCE RLS`, 按月 Range 分区, PL/pgSQL, 无锁物化视图) + Redis 7（宿主机 `16379`）
- **Services**：`services/core-java`（Spring Boot 3.4 + MyBatis + JDK 21，8080/18080）、`services/ai-python`（FastAPI + `psycopg3` + `jieba` + `PyMuPDF`/`python-docx` + DeepSeek-V4 `deepseek-flash`，8000）
- **Frontend**：`frontend/`（React 19 + TS 5.9 + Vite 6 + Tailwind v4 + `@xyflow/react` + `ECharts 5`，5173）

## 4. 不可违背的工程红线
- `infra/docker-compose.yml`：仅用命名卷（禁配 Windows UNC 路径挂载），PG 保留 `shm_size: 2gb` 支撑并行 HNSW 构建。
- `database/migrations/V001~V010`：唯一权威 Schema/函数源（`V009` 含受控演练复原过程 `sp_reset_demo_sandbox()`，`V010` 含 `case_members` 防自我提权、`time_entries` 绝密收紧、存储过程 Fail-Closed 与 `mv_firm_kpi_summary` 预聚合修正）；严禁手改库表，变更必须新增 `V0XX__*.sql`。
- **RLS 安全铁律**：业务服务仅连非特权账号 `lexvault_app`（`NOSUPERUSER NOBYPASSRLS`），且必须在事务内 `set_config('app.current_*', val, true)`（等价 `SET LOCAL`），禁止会话级 `SET`。
- **双服务写边界**：Java 是核心业务表唯一写源；Python AI 仅写 `document_chunks`、`ai_agent_checkpoints`、`ai_action_proposals`、`audit_trace_logs`（及异步 Worker 回写 `document_versions.index_status` / `outbox_events.status` 状态位）。
- **账务不可变**：`payment_ledger` 禁 `UPDATE`/`DELETE`（权限 + 触发器双拦截），错账走 `sp_reverse_payment()` 红冲。
- **交接纪律**：每个 Sprint 结束落盘 `docs/sprints/Sprint_0X_交付与交接文档.md` 并同步主索引。

## 5. 当前状态与交付基线（截至 2026-12-30 · `v1.0-defense` + 全栈 QA 门禁与双轨 CI/CD）
- **已完成（Sprint 1~6 + V010 加固 + DeepSeek-V4 + 全栈 QA 质量门禁与双轨 CI/CD）**：
  - **内核与后端**：22 表内核与 9 表 `FORCE RLS`（`V010` 封堵 `case_members` 自提权并修正 MV 合同额聚合，DB 内核 **11 项全绿**）、Java 核心服务（`FinanceMapper`/`OutboxMapper` 继承 `cases` RLS、`can_view_finance` 校验、`demo-switch` 限定 3 黄金律师、回滚清理孤儿文件、6 项集成全绿）、Python AI（DeepSeek-V4 `deepseek-flash` 流式 RAG、全量按租户+律师隔离的 Redis 语义缓存、30s JWT `leeway` 时钟偏斜容忍与 JSON Mode Agent，6 项集成全绿）、`V008` 调优与 4 组压测验收（详见 `docs/sprints/Sprint_01~06_交付与交接文档.md`）。
  - **前端 3 层体验**：7 幕品牌门面首页 → 独立登录页（底部 3 角色快捷通道）→ 7 页专注工作台（股权穿透 / 并发抢单 / 时态审理 / AI 审批 / 红冲财务 / 保密墙含「承办律师授权管理」 / 系统评测含 `Exp 5` 软件测试与 AI 质量门禁面板）+ `Engine X-Ray` 解说抽屉 + 浏览器刷新/一键复原数据。
  - **全栈 QA 与双轨 CI/CD**：落地 Staging 全隔离脚本（`staging_env.sh`）、Vitest（6 文件 **18 passed**）、`tests_qa/` 全栈套件（L2 API/Schemathesis **96** + L3 OWASP 安全 **27** + 离线 AI Evals **10** + L4 Playwright E2E **8** = **141 passed**，在线 LLM-as-a-Judge 与 k6 3 轮全绿，闭环 7 项真实缺陷）、零 `docker.sock` 本地离线 `Gitea + Jenkins + WSL2 WebSocket Agent` + `deploy_lexvault_safe.sh` 自动回滚发布与云端 `GitHub Actions`（`gitea` + `github` 双远程全绿）。
  - **正式提交与答辩交付**：官方 2026 模板实验报告（`数据库应用系统课设报告_谭超_241210400309_LexVault.docx`）、`docs/delivery/html_guides/` 离线 HTML 指南、一键启停脚本（`一键启动LexVault.bat` / `一键停止LexVault.bat` / `一键启动CI.bat` / `一键停止CI.bat`）及 Sprint 6 归档套件（`docs/delivery/`）。
