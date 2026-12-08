# AGENTS.md — LexVault 项目速查与工程红线

## 1. 一句话定位
**LexVault** 是《数据库应用系统课程设计》旗舰项目（依托校企题 #47）：面向律师事务所的智能案件协作、合规台账与法律 RAG 审理系统，核心建立在 PostgreSQL 17 多模一体化引擎与内核级 RLS 法律防火墙之上。

## 2. 怎么跑起来（已验证入口）
```bash
# 1. 启动 PostgreSQL 17 (pgvector 0.8.7, 端口 5432) + Redis 7 (端口 16379，避开 WSL 本机 6379)
docker compose -f infra/docker-compose.yml up -d --wait

# 2. 跨平台全量迁移（V001~V007）与金标准种子数据（S001，演示密码 LexVault@2026）
python3 database/scripts/migrate.py --reset --seed

# 3. 运行 10 项数据库内核验收测试 & 无锁刷新物化视图 KPI
pytest database/tests/test_db_kernel.py -v
python3 database/scripts/refresh_kpi_mv.py

# 4. 运行 Java 核心业务服务 L2 集成测试 / 启动服务（端口 8080，OpenAPI: /swagger-ui.html）
cd services/core-java && mvn test -B
cd services/core-java && mvn spring-boot:run

# 5. 变更表结构后同步导出零误差数据字典
python3 database/scripts/export_data_dictionary.py --out docs/05_数据库数据字典_自动导出.md
```

## 3. 技术栈基线
- **DB & Cache**：PostgreSQL 17 (`pgvector` **1024 维 `BAAI/bge-m3`**, `pg_trgm`, `btree_gist`, `RLS`, 按月 Range 分区, PL/pgSQL, 无锁物化视图) + Redis 7（宿主机端口 `16379`）
- **Services**：
  - `services/core-java`（✅ **Sprint 2 已交付**：Spring Boot 3.4 + MyBatis 原生 SQL + JDK 21，端口 8080）
  - `services/ai-python`（规划中 · Sprint 3：FastAPI + `psycopg3` + `jieba` + `BAAI/bge-m3`，端口 8000）
- **Frontend（规划中 · Sprint 4）**：`frontend/`（React + TypeScript + Vite + Tailwind + shadcn/ui，端口 5173）

## 4. 目录结构与不可违背的工程红线
- `infra/docker-compose.yml`：仅使用命名卷（禁配 Windows UNC 路径挂载）。
- `database/migrations/V001~V007`：唯一权威 Schema 源；严禁手改库表，变更必须新增 `V00X__*.sql`。
- **RLS 安全铁律**：业务服务必须连接非特权账号 `lexvault_app`（禁 `SUPERUSER`/`BYPASSRLS`），且必须在事务内用 `set_config('app.current_*', val, true)`（等价 `SET LOCAL`），禁止会话级 `SET` 防连接池串号。
- **双服务写边界**：Java 是核心业务表唯一写源；Python AI 只能写 `document_chunks`、`ai_agent_checkpoints`、`ai_action_proposals`、`audit_trace_logs`，严禁 AI 裸写案件/日程/账务表。
- **账务不可变**：`payment_ledger` 禁止 `UPDATE`/`DELETE`（权限 + 触发器双层拦截），错账一律走 `sp_reverse_payment()` 红冲。
- **交接纪律**：每个 Sprint 结束必须在 `docs/sprints/Sprint_0X_交付与交接文档.md` 落盘实测结果与交接清单。

## 5. 当前状态与下一步（截至 2026-12-08）
- **已完成**：
  - **Sprint 1**：22 张表 DDL、RLS、5 大存储过程/检索函数、数据字典自动导出、10/10 内核测试通过（详见 `docs/sprints/Sprint_01_交付与交接文档.md`）。
  - **Sprint 2**：Git `main`/`dev` 基线、`services/core-java`（58 个源文件，`RlsDataSourceTransactionManager` 事务级 `SET LOCAL`、JWT + BCrypt/Demo 切号、客户图谱 + 冲突锁 + 并发抢单、多版本文书上传 + Redis Stream Outbox Relay、红蓝探针、红冲财务 + 物化视图 KPI、HITL 审批引擎）、6/6 L2 集成测试连续两轮通过（详见 `docs/sprints/Sprint_02_交付与交接文档.md`）。
- **下一步**：启动 **Sprint 3**（按 `docs/02_企业级开发排期与里程碑规划.md` 与 `Sprint_02` 冻结契约实现 `services/ai-python`：Redis Stream 异步向量化 Worker、时态混合检索 Legal RAG + Redis 语义缓存 + SSE、办案审查 Agent 与 60 题评测集）。
