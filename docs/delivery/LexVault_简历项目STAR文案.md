# LexVault 个人简历 STAR 终版文案（全量实测量化数据版）

> **说明**：所有指标均来自 Sprint 5 满载库（10,002 案 / 80,002+ 财务 / 200,002 条 1024 维向量 / 500,002 条分区日志）实测 JSON 工件，可经 `benchmarks/` 脚本一键复现，面试官深挖任一数字均可给出 `EXPLAIN ANALYZE` 依据。

---

## 版本一：旗舰全栈 + AI Agent 岗（推荐投递互联网大厂 / AI 应用工程 / 全栈开发）

> **LexVault — 律所智能案件协作、合规台账与法律 RAG 审理系统**（核心架构与全栈开发）  
> `PostgreSQL 17 (pgvector / RLS / Partitioning)` · `Spring Boot 3.4` · `MyBatis` · `FastAPI` · `Redis 7` · `React 19 (TS)`
> - **项目背景**：针对律所多层股权利益冲突、涉密并购案 AI 越权泄露、新旧法条时态误引与高并发账务超核四大合规痛点，设计基于 **PostgreSQL 17 多模一体化引擎** 与 **Java/Python 双服务写边界** 的近生产级企业应用系统（22 张规范表 + 5 大工作台 + 全局 `Engine X-Ray` 数据库遥测抽屉）。
> - **内核级 RLS 法律防火墙**：在 9 张敏感业务与 AI 表启用 `ENABLE + FORCE RLS`，运行期绑定非特权账号 `lexvault_app`（禁用 `BYPASSRLS`）；重写 Spring `RlsDataSourceTransactionManager.doBegin()` 与 `psycopg3` 事务上下文强制注入 **`SET LOCAL`**。在 20 万切片规模 95 次自动化红蓝对抗（漏写 `WHERE` / 8 表 IDOR / 10 轮 Prompt 注入 / 100 并发挤压复用 5 条物理连接池）中实现 **0 行泄露、0 串号、100% 拦截**。
> - **复杂图事务、不可变财务与 Outbox 同步**：基于 3 跳 `WITH RECURSIVE`（路径数组防环路）+ 有序对 `pg_advisory_xact_lock` 实现利益冲突防穿透与绝密案标题自动脱敏；以 `SELECT ... FOR UPDATE` + 幂等键 + 不可变红冲触发器保障 **100 并发下 0 脏案、15,001 张账单借贷差额 ¥0.00**（对比无锁对照组 25 脏案与 ¥122.5 万差额）；通过 **Transactional Outbox (`SKIP LOCKED`) + Redis Stream** 实现 Java 文书上传与 Python 异步向量化幂等最终一致。
> - **时态混合 Legal RAG 与 HITL Agent**：结合 `btree_gist` 法条不重叠排除约束、预分词 GIN 与 `pgvector` 1024 维 HNSW 构建单 SQL RRF 混合检索，在 20 万满载库 60 题评测集上实现 **Recall@5 98.0%（口语纠纷较纯全文从 5% 升至 95%）、MRR 0.9217、新旧《公司法》时态准确率 100%**；引入 RLS 作用域隔离的 Redis 两级语义缓存将高频咨询延迟从 `140.2 ms` 降至 **`0.79 ms`（177x，Token 降幅 100%）**；设计 4 步 PG Checkpoint 办案 Agent 与 **HITL 提案审批机制**，阻断 AI 幻觉直写核心表。
> - **20 万/50 万满载性能调优**：完成 84 万记录三层压测灌库（`BINARY COPY` + `shm_size: 2gb` 41.25s 建 1.56GB HNSW）；通过 `EXPLAIN (ANALYZE, BUFFERS)` 诊断并落盘 `V008` 优化——内联 RLS Semi-Join 并重构混合检索 CTE，将 `hybrid_legal_search` 延迟从 `844.7 ms` 降至 **`3.89 ms`（217x）**，HNSW `ef_search=64` P95 达 **`5.91 ms`（96.7x）**，50 万按月分区日志裁剪削减 **91.21% I/O**、Top-40 查询从 `61.14 ms` 降至 **`0.27 ms`（228x）**。

---

## 版本二：后端 / 数据库 / 基础架构岗精简版（适合一页纸高密度简历）

> **LexVault — 基于 PostgreSQL 17 多模引擎的律所合规台账与法律 RAG 系统**  
> `Java (Spring Boot 3 / MyBatis)` · `Python (FastAPI)` · `PostgreSQL 17 (RLS / pgvector / 分区 / PL/pgSQL)` · `Redis 7`
> - **引擎级多租户安全与并发控制**：基于 PG `FORCE RLS` + 重写 Spring 事务管理器 `SET LOCAL` 注入实现连接池零串号隔离（100 并发复用 5 连接 **0 串号**、95 次越权探针 **0 泄露**）；以 `WITH RECURSIVE` + `pg_advisory_xact_lock` 与 `FOR UPDATE` + 不可变红冲触发器消除并发立项穿透与财务超核（100 并发 **0 脏数据**、全库 15,001 账单 **¥0 差额**）。
> - **异步解耦与时态混合检索**：落地 `Transactional Outbox + Redis Stream` 跨服务幂等向量化与 HITL 提案审批写边界；单 SQL 融合 `btree_gist` 时态区间、GIN 全文与 HNSW 向量（60 题评测 **Recall@5 98% / 时态 100%**），叠加 Redis 语义缓存延迟降至 **`0.79 ms`（177x）**。
> - **大规模内核慢查询调优**：在 20 万 1024 维向量 + 50 万分区日志满载下，通过 `EXPLAIN ANALYZE` 定位不透明 RLS 函数阻断 Semi-Join、Generic Plan 退化与缺失分区覆盖索引问题，实施 `V008` 调优使混合检索 **`844.7 ms → 3.89 ms`（217x）**、50 万审计分页 **`61.14 ms → 0.27 ms`（228x）**、分区裁剪 **I/O -91.21%**。

---

## 版本三：面试 60 秒口述电梯演讲 & 量化指标速查卡

### 60 秒口述结构（S-T-A-R）
1. **Situation（10s）**：传统律所软件只做 CRUD，解决不了多层股权利益冲突、绝密并购案 AI 泄密、新旧法条误引和并发错账。
2. **Task（10s）**：我主导设计了一套基于 **PostgreSQL 17 单引擎多模底座 + Java/Python 双服务** 的企业级系统 LexVault，要在 20 万向量和 50 万日志满载下做到 0 越权、0 脏数据和亚十毫秒级检索。
3. **Action（25s）**：核心做了四件硬核的事——① 把安全下沉到 PG `FORCE RLS`，并重写 Spring 事务管理器保证连接池 `SET LOCAL` 零串号；② 用 `WITH RECURSIVE` + 咨询锁和 `FOR UPDATE` + 禁改红冲触发器守住立项与财务一致性；③ 用 Outbox + Redis Stream 解耦文档向量化，并设计 HITL 提案表禁止 AI 直写核心表；④ 满载灌库后通过 `EXPLAIN ANALYZE` 揪出 RLS 阻断 Semi-Join 和 Generic Plan 退化两个深坑做了 V008 调优。
4. **Result（15s）**：最终 20 万向量检索 P95 `5.91 ms`（96.7x），混合检索从 `844.7 ms` 压到 `3.89 ms`（217x），60 题 RAG Recall@5 98%、时态 100%，100 并发 0 脏数据，95 次红蓝攻防 0 行泄露。

### 面试官深挖数字速查表（背熟即可秒杀）

| 维度 | 核心指标 | 实测精确数值 |
| :--- | :--- | :--- |
| **数据规模** | 满载灌库总耗时 / 总规模 | **84.76 s** / **~84 万条**（10,002 案、200,002 向量、500,002 日志、80,002+ 财务） |
| **向量调优** | HNSW (`m=16, ef_c=64, ef_s=64`) | P95 **`5.91 ms`**（Exact `571.46 ms`，**96.69x**），I/O 块 **-99.87%**，体积 `1,563 MB`，建索引 `41.25 s` |
| **V008 调优** | `hybrid_legal_search` / 审计 Top-40 | **`844.70 ms → 3.89 ms`（217x）** / **`61.14 ms → 0.268 ms`（228x，54 块）** |
| **分区与 MV** | 50 万分区裁剪 / 合伙人 KPI MV | I/O **`10,645 → 936` 块（-91.21%）** / **`49.85 ms → 0.36 ms`（138.5x）** |
| **RAG 与缓存** | 60 题评测 / Redis 精确命中 | **Recall@5 98.0%、MRR 0.9217、时态 100%** / **`140.20 ms → 0.79 ms`（177x，Token -100%）** |
| **并发一致性** | 50/100 并发立项 & 核销 | 无锁 **25 脏案 / ¥122.5 万差额** vs 加锁 **0 脏案 / 15,001 账单 ¥0.00 差额** |
| **RLS 安全** | 20 万规模红蓝回放 | **95 次越权探针 0 泄露（100%）**；100 并发复用 5 连接 **0 串号 / 0 误杀** |
