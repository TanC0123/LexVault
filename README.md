# LexVault — 律所智能案件协作、合规台账与法律 RAG 审理系统

> **《数据库应用系统课程设计》旗舰工程（依托校企参考题 #47《律师事务所案件与收费台账管理系统》）**

## 技术架构栈
- **数据库引擎**：PostgreSQL 17（`pgvector` 1024 维 `BAAI/bge-m3` + `pg_trgm` + `btree_gist` + `RLS` 行级安全 + 按月 Range 分区 + PL/pgSQL 存储过程 + 无锁物化视图）
- **缓存与异步队列**：Redis 7（Stream 异步向量化管线 + 语义缓存 + 限流）
- **核心业务后端**：Java（Spring Boot 3 + MyBatis 原生 SQL）
- **AI 与评测服务**：Python（FastAPI + `psycopg3` + `jieba` + `BAAI/bge-m3`）
- **前端工作台**：React 19 + TypeScript 5.9 + Vite 6 + Tailwind CSS v4（`shadcn/ui` 风格原语）+ `React Flow` + `ECharts 5`

## 文档导航
- [AGENTS.md](./AGENTS.md)（AI 助手与接手团队 60 行速查规则）
- [01_项目立项与总体技术设计蓝图.md](./docs/01_项目立项与总体技术设计蓝图.md)
- [02_企业级开发排期与里程碑规划.md](./docs/02_企业级开发排期与里程碑规划.md)
- [03_海量数据构建与合成方案.md](./docs/03_海量数据构建与合成方案.md)
- [04_项目风险台账与应对方案.md](./docs/04_项目风险台账与应对方案.md)
- [05_数据库数据字典_自动导出.md](./docs/05_数据库数据字典_自动导出.md)
- [Sprint 1 交付与交接文档](./docs/sprints/Sprint_01_交付与交接文档.md)
- [Sprint 2 交付与交接文档](./docs/sprints/Sprint_02_交付与交接文档.md)
- [Sprint 3 交付与交接文档](./docs/sprints/Sprint_03_交付与交接文档.md)
- [Sprint 4 交付与交接文档](./docs/sprints/Sprint_04_交付与交接文档.md)
- [Sprint 5 交付与交接文档](./docs/sprints/Sprint_05_交付与交接文档.md)
- [Sprint 6 交付与结项验收文档](./docs/sprints/Sprint_06_交付与交接文档.md)

## 正式课程设计与答辩交付物（`v1.0-defense`）
- [《数据库应用系统课程设计说明书》（Markdown 权威源码）](./docs/delivery/LexVault_数据库应用系统课程设计说明书.md) / [Word 正式排版版（.docx）](./docs/delivery/LexVault_数据库应用系统课程设计说明书.docx)
- [答辩演示文稿（14 页 Chambers & Steel 架构片，含演讲者备注）](./docs/delivery/LexVault_答辩.pptx)
- [8 分钟答辩演练剧本、10 道高频追问应答与 L5 检查清单](./docs/delivery/LexVault_8分钟答辩剧本与高频追问应答.md)
- [个人简历 STAR 终版文案（全量实测数据版）](./docs/delivery/LexVault_简历项目STAR文案.md)
- [1080P 离线答辩兜底演示视频](./docs/delivery/backup_demo.mp4) & 答辩前一键预热脚本 `docs/delivery/scripts/demo_preflight.py`

## 快速启动与验证（Sprint 1 ~ Sprint 5 全栈与海量压测闭环）
```bash
# 1. 启动 PostgreSQL 17 (pgvector, 5432, shm_size: 2gb) + Redis 7 (16379)
docker compose -f infra/docker-compose.yml up -d --wait

# 2. 初始化 Python 3.12 虚拟环境（首次运行执行）
cd services/ai-python && uv venv --python 3.12 && uv pip install -e '.[dev]' && cd ../..

# 3. 执行全量版本化迁移（V001~V008）与金标准种子数据（S001，演示密码 LexVault@2026）
services/ai-python/.venv/bin/python database/scripts/migrate.py --reset --seed

# 3b. （可选）灌入 Sprint 5 三层海量数据（1万案件 / 8万+财务 / 20万向量 / 50万分区日志）并复现 4 组实验
services/ai-python/.venv/bin/python benchmarks/seed_scale_data.py
services/ai-python/.venv/bin/python benchmarks/exp1_scale_index_perf.py
services/ai-python/.venv/bin/python benchmarks/eval_rag.py --no-seed
services/ai-python/.venv/bin/python benchmarks/exp3_concurrency_stress.py
services/ai-python/.venv/bin/python benchmarks/exp4_rls_redblue_replay.py

# 4. 运行 10 项数据库内核自动化验收测试 & 无锁刷新物化视图 KPI
services/ai-python/.venv/bin/pytest database/tests/test_db_kernel.py -v
services/ai-python/.venv/bin/python database/scripts/refresh_kpi_mv.py

# 5. 运行 Java 核心业务服务 L2 集成测试 / 启动服务（8080，OpenAPI: /swagger-ui.html）
cd services/core-java && mvn test -B
cd services/core-java && mvn spring-boot:run

# 6. 运行 Python AI 引擎 L2 集成测试、60 题 RAG 评测与启动服务（8000，OpenAPI: /docs）
services/ai-python/.venv/bin/python benchmarks/eval_rag.py
services/ai-python/.venv/bin/pytest services/ai-python/tests/test_ai_service.py -v
cd services/ai-python && .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000

# 7. 启动 React + TypeScript 前端五大工作台（5173，首次运行 cd frontend && pnpm install）
#    注：若 WSL 本机 8080 被占用，Java 加 --server.port=18080，前端传 VITE_JAVA_API_TARGET=http://127.0.0.1:18080
cd frontend && pnpm run dev

# 8. 从 PG 17 实时导出零误差数据字典
services/ai-python/.venv/bin/python database/scripts/export_data_dictionary.py --out docs/05_数据库数据字典_自动导出.md
```
