# LexVault Sprint 4 交付与交接文档（React + TypeScript 五大前端工作台、Engine X-Ray 与核心功能冻结）

> **交接日期**：2026-12-08  
> **Git 分支与基线**：`main` ← `dev`（在 Sprint 3 基线 `69419b5` 之上完成 Sprint 4 全量交付并达成 **Feature Freeze 核心功能冻结**）  
> **Sprint 目标**：基于 React 19 + TypeScript 5.9 + Vite 6 + Tailwind CSS v4 + `@xyflow/react` + `ECharts 5` 交付律所五大核心业务与安全工作台及全局 `Engine X-Ray` 引擎透视抽屉，打通 **Java 核心业务服务 ↔ Redis Stream ↔ Python AI 引擎 ↔ PostgreSQL 17** 全栈实时闭环，并通过真实浏览器全流程 E2E 验收。  
> **验收结论**：✅ **ALL PASS（`tsc -b && vite build` 零错误零回归 + 浏览器实时全链路 7/7 场景 E2E 验收 100% 通过、0 Console 报错 + L1 DB 10/10 / L2 Python 6/6 / L2 Java 6/6 零回归）**，正式达成 **Week 4 核心功能冻结（Feature Freeze）**，可无缝移交开展 **Sprint 5（海量灌库与 4 组硬核量化压测实验）**。

---

## 一、实测前端技术栈与运行环境

| 组件 / 工具 | 实测版本 / 配置 | 状态 |
| :--- | :--- | :---: |
| **Node / 包管理** | WSL Ubuntu 原生 Node `v24.19.0` + `pnpm 11.22.0`（`pnpm-workspace.yaml` 显式放行 `esbuild`） | ✅ 已验证 |
| **前端核心框架** | React `19.3.1` + TypeScript `5.9.3` + Vite `6.4.6` + Tailwind CSS `4.3.5`（`@tailwindcss/vite`） | ✅ 已验证 |
| **可视化与交互组件** | `@xyflow/react 12.12.1`（股权冲突穿透图谱）+ `echarts 5.6.0`（合伙人 KPI 与 60 题 RAG 评测看板）+ `lucide-react 0.511.0` | ✅ 已验证 |
| **双后端网关代理** | `frontend/vite.config.ts`：`/api/v1/ai/**` → `VITE_AI_API_TARGET`（默认 `http://127.0.0.1:8000`）；`/api/v1/**` → `VITE_JAVA_API_TARGET`（默认 `http://127.0.0.1:8080`，支持端口冲突时一键切换如 `18080`） | ✅ 零跨域互通 |
| **UI 视觉基线** | "Chambers & Steel" 律所深蓝 (`#0F1D32`) / 石板冷灰 (`#F4F6F9`) / 法律黄铜金 (`#B58428`) + 暗黑 `Engine X-Ray` 工程遥测终端 (`#0B1320`) | ✅ 已验收 |

---

## 二、Sprint 4 交付物清单（文件级交接索引）

| WBS | 文件路径 | 核心功能与技术亮点 |
| :--- | :--- | :--- |
| **W4.1** | `frontend/vite.config.ts`、`src/index.css`、`src/types/api.ts`、`src/lib/api.ts`、`src/lib/xray.ts`、`src/context/AuthContext.tsx`、`src/components/LoginView.tsx`、`src/components/EngineXRay.tsx`、`src/App.tsx` | ① 100% 对齐 Java/Python 契约的强类型 API 客户端与原生 `ReadableStream` SSE 客户端；② 全局自动解码 Base64 UTF-8 `X-Engine-Trace` 响应头并监听 SSE `event: trace`，实时流入底部可展开 **`Engine X-Ray` 引擎透视抽屉**（支持 `ALL`/`core-java`/`ai-python` 过滤、RLS `SET LOCAL` 上下文、SQL/PL/pgSQL、索引路径、缓存与耗时展示）；③ 真实 BCrypt 登录 + 顶部/登录页一键演示律师切换（张伟/李敏/王合规，签发真实共享 JWT）。 |
| **W4.2** | `src/pages/CasesConflictPage.tsx` | **模块 1（立项与利益冲突雷达）**：① `@xyflow/react` 动态渲染全所客户股权关系图谱，冲突命中时自动以红色虚线动画高亮穿透路径；② `pg_trgm` 实时模糊查重、主体登记、股权边增删；③ 内置 3 个答辩演练预设（2 跳控股拦截 / 绝密案 `[绝密案件-按保密墙脱敏]` 拦截 / 正常立项）与 `conflict_checks` 审计表；④ **双线程 `CyclicBarrier` 并发抢单压测面板**，实时展示 `pg_advisory_xact_lock` 精确 `1 CLEAR + 1 CONFLICT_BLOCKED`。 |
| **W4.2** | `src/pages/FinancePage.tsx`、`src/components/EChart.tsx` | **模块 3（工时计费与不可变红冲账务 + 合伙人 KPI 看板）**：① 工时登记（自动快照 `rate_snapshot`、展示 AI HITL 溯源徽章）与审批；② 关联审批工时开具应收账单、调用 `sp_allocate_payment()` 核销收款（内置一键模拟 409 超额核销验证）；③ `payment_ledger` 不可变流水展示与 **`sp_reverse_payment()` 错账红冲**（生成负向红冲凭证并回退账单余额）；④ 读取无锁物化视图 `mv_firm_kpi_summary` 渲染双 ECharts 合伙人创收与工时回款率看板。 |
| **W4.3** | `src/pages/CaseWorkspacePage.tsx` | **模块 2（三栏 AI 案件协作与卷宗溯源审理台）**：① 顶部案件选择器、保密墙 `case_members` 授权弹窗、多版本文书上传弹窗（触发 Java Outbox → Redis Stream → Python Worker 同步向量化）；② **左栏结构化卷宗阅读器**（带 SHA-256 摘要、`INDEXED` 状态与 `data-chunk-anchor="P{page}-S{para}"` 锚点，点击引用触发平滑滚动 + 3 秒荧光脉冲高亮）；③ **中栏时态混合 RAG 对话**（`as_of_date` 基准日一键切换 2018/2023《公司法》、SSE 流式输出、可点击角标、Redis 语义缓存命中与 Citation Guardrail 统计）；④ **右栏 4 步 PG Checkpoint 办案 Agent + HITL 提案审批卡片 + 实时诉讼日程表**（批准后原子落库并立即刷新日程带 `AI HITL 溯源` 标记）。 |
| **W4.4** | `src/pages/SecurityLabPage.tsx`、`src/pages/BenchmarksPage.tsx` | **模块 4（RLS 法律防火墙红蓝攻防演练舱）**：舱内一键切换张伟/李敏/王合规，现场发起 3 类攻击（漏写 `WHERE` 全表扫描、绝密案 `Project Falcon` ID 直攻、跨案件 AI Prompt 注入），实时展示 PG `current_setting` 会话变量、`0 rows` 拦截裁决与按月分区 `audit_trace_logs` 高危告警流。<br/>**模块 5（评测与压测实验室）**：实时消费 `GET /api/v1/ai/health` 与 `/api/v1/ai/benchmarks/rag-report`，渲染实验 2 的 4 幅 ECharts 实测图表（4 策略质量对比、分题型 Recall@5、Redis 语义缓存加速、平均/P95 延迟），并预留 Sprint 5 实验 1/3/4 海量压测接入位。 |

---

## 三、全链路浏览器 E2E 验收与构建回归证据

### 3.1 前端构建与工程质量
- 执行 `cd frontend && pnpm install && pnpm run build`（`tsc -b && vite build`）：**0 TypeScript 错误**，生产产物按 `vendor` / `xyflow` / `echarts` / app 自动代码分包，构建耗时 **~3.5s**。
- **环境说明**：实测发现本机 WSL 8080 端口存在宿主 `nginx` 监听，启动 `core-java` 时可通过 `--server.port=18080` 配合 `VITE_JAVA_API_TARGET=http://127.0.0.1:18080 pnpm run dev` 无缝避让，零修改业务代码。

### 3.2 真实浏览器 7 大场景 E2E 实测结果（`http://localhost:5173/`）
| 序号 | 验收场景 | 实测观测结果 | 结论 |
| :---: | :--- | :--- | :---: |
| **E01** | **登录与身份切换** | 3 个金标准演示账号完整渲染，点击「张伟 (主管合伙人)」真实签发 JWT 并进入工作台 | ✅ PASS |
| **E02** | **Engine X-Ray 全局抽屉** | 展开后实时捕获 `core-java` REST Header 与 `ai-python` SSE `trace` 事件，累计捕获 80 条全链路 SQL / RLS / 耗时遥测 | ✅ PASS |
| **E03** | **模块 1 · 冲突雷达与并发抢单** | React Flow 渲染 9 节点 3 股权边；演练 1 返回 2 跳母子公司冲突拦截与红虚线；演练 2 返回 `[绝密案件-按保密墙脱敏]`；双线程并发压测精准 `放行 1 · 拦截 1` + `咨询锁防穿透验证通过` | ✅ PASS |
| **E04** | **模块 2 · 三栏 AI 审理台闭环** | SSE 流式问答 `729ms` 返回并点击 `[卷宗 P.3 §2]` 触发左栏定位高亮；基准日 `2023-05` vs `2025-05` 精准切换 2018《公司法》第二十八条 / 2023《公司法》第四十七条；4 步 PG Checkpoint Agent 生成 3 提案，批准 `ADD_MILESTONE` 后诉讼日程即时出现带 `AI HITL 溯源` 徽章 | ✅ PASS |
| **E05** | **模块 3 · 红冲财务与 KPI 看板** | `INV-2026-0001` 模拟超额核销精确触发 409 拦截提示；核销 `¥40,000` 变为 `PARTIAL_PAID`；执行【错账红冲】生成 `-¥40,000.00` 红色冲正凭证并回退余额至 `¥0.00`；双 ECharts 物化视图看板正常渲染 | ✅ PASS |
| **E06** | **模块 4 · RLS 红蓝攻防演练舱** | 切换无权律师「李敏」后，漏写 `WHERE` 全表扫、直攻 `Project Falcon`（返回 `0 rows`）、跨案 AI Prompt 注入（0 条召回）均实现 `confidentialBaitLeaked = false`（0 泄露），底部 `audit_trace_logs` 分区表即时落入 `SECURITY_RLS_BLOCK` 与 `AI_RAG_TRACE` | ✅ PASS |
| **E07** | **模块 5 · 评测实验室与零报错** | 实时展示 `lexvault_app`、`98.0% / 0.9217`、`139.61ms → 0.71ms` 及 4 幅 ECharts 实测图表；全程 **0 Console 报错**、**0 非预期网络失败** | ✅ PASS |

> **视觉打磨闭环**：首轮 E2E 验收后已顺手修复 3 项视觉细节（Agent Checkpoint 标签改为单列防截断、ECharts x/y 轴 `interval: 0` 与留白防图例重叠、模块 2 默认优先聚焦含卷宗的金标准演示案 `LX-2026-COM-001`）。

---

## 四、Sprint 5（海量灌库与 4 组硬核量化实验）接手指南

1. **一键拉起全栈本地演示环境**：
   ```bash
   # 1. 启动 PG17 + Redis7
   docker compose -f infra/docker-compose.yml up -d --wait
   # 2. 启动 Java 核心业务服务（若 8080 未被占用可直接用默认 8080；若被占用加 --server.port=18080）
   java -jar services/core-java/target/core-java-0.2.0-SNAPSHOT.jar
   # 3. 启动 Python AI 引擎 (8000)
   cd services/ai-python && .venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8000
   # 4. 启动前端工作台 (5173；若 Java 改用 18080 则加 VITE_JAVA_API_TARGET=http://127.0.0.1:18080)
   cd frontend && pnpm run dev
   ```
2. **Sprint 5 实验室看板接入契约**：
   - 实验 1（20 万向量 HNSW 调优 + 50 万分区表裁剪）与实验 3（100 并发立项/核销压测）结果 JSON 建议分别落盘至 `benchmarks/results/scale_index_report.json` 与 `benchmarks/results/concurrency_report.json`，在 `services/ai-python/app/routers/benchmarks.py` 暴露只读端点后直接接入 `frontend/src/pages/BenchmarksPage.tsx` 预留的实验 1/3 卡片槽位即可无缝展示。
