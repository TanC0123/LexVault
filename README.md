# LexVault — 律所智能案件协作、合规台账与法律 RAG 审理系统

> **《数据库应用系统课程设计》旗舰工程（依托校企参考题 #47《律师事务所案件与收费台账管理系统》）**

## 技术架构栈
- **数据库引擎**：PostgreSQL 17（`pgvector` 1024 维 `BAAI/bge-m3` + `pg_trgm` + `btree_gist` + `RLS` 行级安全 + 按月 Range 分区 + PL/pgSQL 存储过程 + 无锁物化视图）
- **缓存与异步队列**：Redis 7（Stream 异步向量化管线 + 语义缓存 + 限流）
- **核心业务后端**：Java（Spring Boot 3 + MyBatis 原生 SQL）
- **AI 与评测服务**：Python（FastAPI + `psycopg3` + `jieba` + DeepSeek-V4 `deepseek-flash` + 1024 维 `BAAI/bge-m3` / 离线 `hash_semantic_1024`）
- **前端体验**：React 19 + TypeScript 5.9 + Vite 6 + Tailwind CSS v4 + `React Flow` + `ECharts 5`（3 层架构：7 幕品牌门面首页 → 独立规范登录页 → 7 页低密度工作台 + 白话 `Engine X-Ray` 解说台 + 刷新/一键复原演练数据）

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

## 正式课程设计与答辩交付物（`v1.0-defense` + 2026-12-23 交付同步）
- **正式提交实验报告（官方 2026 模板 · 含封面与任务书）**：[数据库应用系统课设报告_谭超_241210400309_LexVault.docx](./数据库应用系统课设报告_谭超_241210400309_LexVault.docx)（打印前 Word 中对目录按 `F9` 更新页码即可）
- **零外网离线答辩交互 HTML 套件（全部统一归档于 `docs/delivery/html_guides/`）**：
  - [LexVault_数据库课设答辩全考点精讲与代码深度辅导手册.html](./docs/delivery/html_guides/LexVault_数据库课设答辩全考点精讲与代码深度辅导手册.html)（**0 基础复习与刷题主力**：11 章全考点精讲 + 22 表可检索字典 + V001~V010 演进 + 30 道自测追问卡）
  - [LexVault_答辩逐字演讲稿_界面演示与代码报告同步分镜.html](./docs/delivery/html_guides/LexVault_答辩逐字演讲稿_界面演示与代码报告同步分镜.html)（**上台提词主力**：7 幕逐字演讲稿 + 内置秒表/纯净提词模式 + IDEA 4 个 SQL 标签页行号 + Word 报告切页同步）
  - [LexVault_甲方小白全视角_从表层界面到底层逻辑与X-Ray读图手册.html](./docs/delivery/html_guides/LexVault_甲方小白全视角_从表层界面到底层逻辑与X-Ray读图手册.html)（**理解系统主力**：行业痛点 + 全页线框图与组件清单 + 1:1 交互式 Engine X-Ray 10 格读图器）
  - 归档参考：[零基础概念精讲与全界面答辩演示剧本](./docs/delivery/html_guides/LexVault_零基础概念精讲与全界面答辩演示剧本.html) · [小白答辩通关宝典](./docs/delivery/html_guides/LexVault_小白答辩通关宝典.html) · [对照报告与代码逐章答辩扫盲全书](./docs/delivery/html_guides/LexVault_对照报告与代码逐章答辩扫盲全书.html) · [零基础数据库三大对象与设计思想全解科普手册](./docs/delivery/html_guides/LexVault_零基础数据库三大对象与设计思想全解科普手册.html)
- **Windows + WSL2 一键启停**：双击根目录 `一键启动LexVault.bat`（自动拉起 Docker/PG17/Redis7，双端检测 Windows+WSL 8080 端口冲突并自动切 `18080`，以 `setsid` 脱离会话后台拉起 Java/Python/前端、绕过本机代理执行 `demo_preflight.py` 体检预热，就绪后自动打开 `http://127.0.0.1:5173`）与 `一键停止LexVault.bat`
- **答辩演示与简历归档套件**：
  - [答辩演示文稿（14 页 Chambers & Steel 架构片，含演讲者备注）](./docs/delivery/LexVault_答辩.pptx)
  - [8 分钟答辩演练剧本、10 道高频追问应答与 L5 检查清单](./docs/delivery/LexVault_8分钟答辩剧本与高频追问应答.md)
  - [个人简历 STAR 终版文案（全量实测数据版）](./docs/delivery/LexVault_简历项目STAR文案.md)
  - [1080P 离线答辩兜底演示视频](./docs/delivery/backup_demo.mp4) & 答辩前一键预热脚本 `docs/delivery/scripts/demo_preflight.py`
  - 技术说明书归档版：[Markdown](./docs/delivery/LexVault_数据库应用系统课程设计说明书.md) / [Word (.docx)](./docs/delivery/LexVault_数据库应用系统课程设计说明书.docx)

## 快速启动与验证（Sprint 1 ~ Sprint 5 全栈与海量压测闭环）
```bash
# 1. 启动 PostgreSQL 17 (pgvector, 5432, shm_size: 2gb) + Redis 7 (16379)
docker compose -f infra/docker-compose.yml up -d --wait

# 2. 初始化 Python 3.12 虚拟环境（首次运行执行）
cd services/ai-python && uv venv --python 3.12 && uv pip install -e '.[dev]' && cd ../..

# 3. 执行全量版本化迁移（V001~V010，含 V009 演练复原过程与 V010 安全/KPI 加固）与金标准种子数据（S001，演示密码 LexVault@2026）
services/ai-python/.venv/bin/python database/scripts/migrate.py --reset --seed

# 3b. （可选）灌入 Sprint 5 三层海量数据（1万案件 / 8万+财务 / 20万向量 / 50万分区日志）并复现 4 组实验
services/ai-python/.venv/bin/python benchmarks/seed_scale_data.py
services/ai-python/.venv/bin/python benchmarks/exp1_scale_index_perf.py
services/ai-python/.venv/bin/python benchmarks/eval_rag.py --no-seed
services/ai-python/.venv/bin/python benchmarks/exp3_concurrency_stress.py
services/ai-python/.venv/bin/python benchmarks/exp4_rls_redblue_replay.py

# 4. 运行 11 项数据库内核自动化验收测试 & 无锁刷新物化视图 KPI
services/ai-python/.venv/bin/pytest database/tests/test_db_kernel.py -v
services/ai-python/.venv/bin/python database/scripts/refresh_kpi_mv.py

# 5. 运行 Java 核心业务服务 L2 集成测试 / 启动服务（8080，OpenAPI: /swagger-ui.html）
cd services/core-java && mvn test -B
cd services/core-java && mvn spring-boot:run

# 6. 运行 Python AI 引擎 L2 集成测试、60 题 RAG 评测与启动服务（8000，OpenAPI: /docs）
services/ai-python/.venv/bin/python benchmarks/eval_rag.py
services/ai-python/.venv/bin/pytest services/ai-python/tests/test_ai_service.py -v
cd services/ai-python && .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000

# 7. 启动 React + TypeScript 前端（5173，默认进入 7 幕品牌门面首页，登录后进入 7 页低密度工作台，首次运行 cd frontend && pnpm install）
#    注：若 WSL 本机 8080 被占用，Java 加 --server.port=18080，前端传 VITE_JAVA_API_TARGET=http://127.0.0.1:18080
#    提示：浏览器 F5 刷新或点击顶栏「复原数据」会调用 POST /api/v1/auth/demo-reset (sp_reset_demo_sandbox)，200ms 恢复 S001 且完整保留 84 万压测库
cd frontend && pnpm run dev

# 8. 从 PG 17 实时导出零误差数据字典
services/ai-python/.venv/bin/python database/scripts/export_data_dictionary.py --out docs/05_数据库数据字典_自动导出.md
```
