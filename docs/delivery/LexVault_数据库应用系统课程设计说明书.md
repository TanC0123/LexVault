# 《数据库应用系统课程设计》课程设计说明书

<div align="center">

## 面向星辰律师事务所的智能案件协作、合规台账与法律 RAG 审理系统（LexVault）

**依托校企融合选题**：#47《律师事务所案件与收费台账管理系统》（AI-Native 深度升维重构版）  
**核心技术底座**：PostgreSQL 17.12（`pgvector 0.8.7` / `RLS` / `btree_gist` / `pg_trgm` / Range Partitioning / PL/pgSQL）+ Redis 7 + Spring Boot 3.4 + FastAPI + React 19  
**版本基线**：`v1.0-defense`（Sprint 1 ~ Sprint 6 全周期验收交付版）  
**交付日期**：2026 年 12 月 9 日

</div>

---

## 摘要

传统律师事务所信息化系统多局限于基础案件录入与手工记账，难以应对律所真实执业中“多层股权穿透利益冲突”“涉密并购案防火墙（Chinese Wall）防 AI 越权泄露”“新旧法规时态交替防幻觉误引”以及“高并发分阶段核销与不可篡改红冲财务”四大刚性合规痛点。

针对上述问题，本项目以 **PostgreSQL 17 多模一体化引擎** 为核心底座，融合关系事务、1024 维 `pgvector` HNSW 向量检索、预分词 GIN 中文全文检索、`btree_gist` 时态排除约束、内核级 **Row-Level Security（RLS）法律防火墙**、按月 Range 分区与无锁刷新物化视图，构建了“**Java 核心强事务业务服务（Spring Boot 3.4 + MyBatis） + Python 异步 AI 审理服务（FastAPI + psycopg3） + Redis 7 异步队列与语义缓存 + React 19 五大工作台及 Engine X-Ray 透视抽屉**”的近生产级全栈数据库应用系统 **LexVault**。

在海量数据验证阶段，系统构建了涵盖 **10,002 件案件、80,002+ 笔工时财务流水、200,002 条 1024 维文档向量切片与 500,002 条跨 12 个月分区审计日志** 的企业级测试集（84.76 秒完成灌库、全库 15,001 张账单借贷守恒 0 差额），并完成 4 组可复现量化基准实验与 `V008` 内核慢查询调优：
1. **多模索引与分区调优**：20 万 1024 维向量在 HNSW（`m=16, ef_construction=64, ef_search=64`）下 P95 延迟从 `571.46 ms` 降至 **`5.91 ms`（96.69x 加速，I/O 块减少 99.87%）**；50 万审计日志按月分区裁剪使单月聚合扫描块数从 `10,645` 降至 **`936`（I/O 减少 91.21%）**；通过 `V008` 将 RLS 策略内联为 Semi-Join 并重构混合检索 CTE，`hybrid_legal_search()` 平均延迟从 `844.70 ms` 骤降至 **`3.89 ms`（217x 加速）**，50 万日志 Top-40 查询从 `61.14 ms` 降至 **`0.268 ms`（228x 加速）**。
2. **时态法律 RAG 与语义缓存**：在 20 万满载库 60 题标注评测集上，`hybrid_rrf_rerank` 实现 **Recall@5 = 98.00%、MRR = 0.9217、新旧法条时态准确率 = 100.00%、越权拦截率 = 100.00%**；Redis 两级语义缓存将高频法规咨询延迟从 `140.20 ms` 降至 **`0.79 ms`（177x 加速，Token 降幅 100%）**。
3. **高并发事务一致性**：在 50/100 真并发（`asyncio.Barrier`）压测下，无锁对照组出现 **25 笔对立脏案** 与 **¥122.5 万元账实差额**；LexVault 借助 `pg_advisory_xact_lock` 与 `SELECT ... FOR UPDATE` + 幂等键实现 **0 笔对立脏案、0 元账实差额、10/10 幂等重放零重复扣款**。
4. **内核级 RLS 安全红蓝验证**：在 20 万切片规模下执行 95 次自动化红蓝对抗探针（漏写 `WHERE` 全表扫、8 张核心表 IDOR 直攻、10 轮 Prompt/SQL 注入与语义缓存串号探测、100 并发复用 5 条物理连接池压测），**泄露行数严格为 0（100.00% 拦截率）**。

---

## 评分标准观测点对齐自查表

| 评分目标 | 权重 | 本说明书对应章节与核心佐证 |
| :--- | :---: | :--- |
| **目标 1：创新意识与应用价值** | 10 分 | 第 1.3 节、第 4.3 节、第 5.3 节：PG 内核级 `FORCE RLS` 法律防火墙、单 SQL 时态混合检索 RRF、Transactional Outbox 跨服务同步、HITL 人工审批事务落库 Agent。 |
| **目标 2（上）：实验系统实现** | 30 分 | 第 4 章、第 5 章、第 8.2 节：22 张规范表 + `V001~V008` 版本化 DDL + 5 大前端工作台 + `Engine X-Ray` 引擎透视抽屉 + L1~L5 自动化测试 100% 全绿。 |
| **目标 2（下）：设计报告与实验数据** | 30 分 | 第 2~4 章、第 6 章、附录 A：规范 E-R 图、3NF 推导与 4 处反范式论证、22 表零误差数据字典、4 组硬核量化实验与 `EXPLAIN (ANALYZE, BUFFERS)` 深度原理归因。 |
| **目标 3：答辩表现、法规与经济社会效益** | 20 分 | 第 7 章与配套答辩文档：紧扣《律师法》《数据安全法》《个保法》《企业会计准则》合规落地、私有化切换能力及律所人效定量收益测算。 |
| **目标 4：方案论证与团队工程规范** | 10 分 | 第 1.3 节、第 8 章：4 大架构技术路线对比论证、6 周 Sprint 里程碑交付文档、双服务契约冻结与风险台账闭环管理。 |

---

## 第 1 章 业务调研、需求分析与技术方案论证

### 1.1 依托企业业务背景与四大核心痛点调研

本课题依托校企参考题 #47《律师事务所案件与收费台账管理系统》，面向中型综合性商事律师事务所（以“星辰律师事务所”为建模对象，涵盖公司并购、商事诉讼、劳动合规、风控审计与合伙人管理条线）开展深度业务建模。通过调研律所真实执业流程与《中华人民共和国律师法》监管规范，提炼出传统 CRUD 案件管理系统无法根治的 **四大业务痛点**：

1. **多层股权穿透利益冲突与并发立项穿透（Conflict of Interest）**  
   《律师法》第三十九条严禁律师在同一案件中为双方当事人担任代理人。现实中对方当事人常通过全资子公司、孙公司或实际控制人隐蔽关联；更棘手的是，当两位合伙人在同一时刻分别为原告和被告发起立项时，应用层“先 `SELECT` 查冲突、再 `INSERT` 建案”存在经典 TOCTOU（Time-of-Check to Time-of-Use）竞态穿透。同时，若命中绝密并购案，系统既要阻断立项，又绝不能把绝密案的交易标的泄露给申请律师（即律所著名的“全所冲突排查 vs 保密墙不可见”悖论）。
2. **涉密案件数据越权与 AI 检索泄密（Chinese Wall 失效风险）**  
   律所承接上市公司并购（如 `Project Falcon` 3.85 亿元股权收购案）时，必须建立严格的“信息隔离墙（Chinese Wall）”，连律所风控官与同所其他律师也无权接触涉密卷宗。传统系统依赖应用层代码手工拼接 `WHERE case_id IN (...)`，一旦某处接口漏写条件、或引入大模型 RAG 向量库后遭遇跨案 Prompt 注入/缓存串号，将酿成灾难性执业泄密事故。
3. **海量卷宗溯源困难与新旧法规时态误引（Temporal Drift）**  
   商事合同纠纷动辄数百页卷宗与数十个历史修订版本；同时法律法规持续迭代（如 2023 年修订、2024 年 7 月 1 日施行的《中华人民共和国公司法》第四十七条将认缴出资改为“五年实缴制”，与 2018 版完全不同）。普通向量库既无法按案件发生时的“适用法律基准日”自动过滤废止法条，也难以防范大模型幻觉捏造虚假法条或页码引用。
4. **工时费率变动污染与财务账实不符风险（Immutability & Concurrency）**  
   律师小时费率随职级晋升每年上调，若历史工时动态关联当前费率会导致历史应收账单金额漂移；财务收款在多渠道并发回调或重复提交时容易引发超额核销；若允许财务人员直接 `UPDATE` 或 `DELETE` 收款流水，则违反《企业会计准则》与审计追踪红线。

### 1.2 角色划分、核心业务用例与非功能性指标

#### 1.2.1 律所核心用户角色与权限矩阵

| 角色枚举 | 演示账号 | 执业职责 | 数据可见域与内核约束 |
| :--- | :--- | :--- | :--- |
| **`PARTNER`（主管合伙人）** | 张伟（`¥2,800/h`） | 案件立项、保密墙授权、工时审批、收款红冲、AI 审理、HITL 批准、合伙人 KPI 看板 | 仅见本人主办或被列入 `case_members` 的案件及卷宗；可通过无锁物化视图查看本所创收 KPI |
| **`ASSOCIATE`（执业律师）** | 李敏（`¥1,200/h`） | 授权案件办案、文书上传、AI 审理、工时登记 | 严格受 `FORCE RLS` 约束，对未授权绝密案在全部 9 张敏感表与 RAG 检索中返回 `0` 行 |
| **`RISK_OFFICER`（风控合规官）** | 王合规（`¥1,800/h`） | 利益冲突审计、公开案元数据督查、RLS 安全告警监控 | 仅可查非绝密公开案元数据及审计日志，对绝密案及其卷宗切片严格 `0` 权限 |
| **`ADMIN`（律所管理员）** | 租户运维角色 | 人员档案与公开案行政监管 | 同样受 `is_confidential` 保密墙约束，运行期连库账号 `lexvault_app` 无 `BYPASSRLS` |

#### 1.2.2 核心业务功能需求（5 大工作台闭环）
1. **模块 1 · 立项与利益冲突雷达**：客户 `pg_trgm` 模糊查重、股权关系图谱维护与可视化、3 跳 `WITH RECURSIVE` 冲突拦截与绝密案标题脱敏、并发立项咨询锁压测演示。
2. **模块 2 · 三栏 AI 案件协作与卷宗溯源审理台**：多版本文书上传（SHA-256 指纹 + 旧版切片自动失效 + Outbox 异步向量化）、左栏结构化段落阅读器（点击角标平滑滚动与 3 秒高亮）、中栏基准日切换时态混合 RAG 与 SSE 流式对话、右栏 4 步 PG Checkpoint 办案 Agent 与 HITL 提案人工审批落库。
3. **模块 3 · 工时计费与不可变红冲财务台账**：工时费率快照填报与审批、分阶段开票、并发安全幂等收款核销（`sp_allocate_payment`）、错账红冲冲正（`sp_reverse_payment`）与无锁物化视图合伙人 KPI 看板。
4. **模块 4 · RLS 法律防火墙红蓝攻防演练舱**：舱内一键切角色，实时发起无 `WHERE` 全表扫、绝密案 ID 直攻与跨案 Prompt 注入，现场见证内核 `0` 行返回与按月分区 `audit_trace_logs` 高危告警流。
5. **模块 5 · 压测与 RAG 评测实验室 + 全局 `Engine X-Ray` 透视抽屉**：展示全部 4 组海量压测实验 ECharts 交互图表；任意操作实时在底部抽屉展示 SQL/存储过程、RLS 上下文、索引路径、缓存状态与毫秒耗时。

#### 1.2.3 非功能性与规模指标基线
- **数据规模基线**：支持单所 **10,000+ 案件、5,000+ 客户实体、12,000+ 股权边、80,000+ 工时与账务流水、200,000+ 条 1024 维文档切片、500,000+ 条审计日志** 的满载运行。
- **查询性能基线**：20 万向量检索 P95 `< 10 ms`；单 SQL 时态混合检索 Avg `< 10 ms`；50 万审计 Top-40 查询 `< 1 ms`；Redis 语义缓存命中 `< 5 ms`；合伙人 KPI 看板读取 `< 1 ms`。
- **安全与一致性红线**：越权访问与跨案 Prompt 注入泄露行数严格 `= 0`；100 并发下对立立项脏案 `= 0`；全库应收账单与核销流水借贷差额 `= ¥0.00`。

### 1.3 关键技术路线方案论证（对齐目标 4）

在系统架构选型阶段，项目组对 4 个核心工程决策进行了系统性可行性与权衡论证：

| 决策议题 | 备选方案 | LexVault 选定方案 | 核心论证依据与权衡结论 |
| :--- | :--- | :--- | :--- |
| **1. 存储底座：多模一体化 vs 双库分离** | MySQL 8 + Milvus / Qdrant 独立向量库 | **PostgreSQL 17.12 多模一体化（`pgvector` + `GIN` + `GiST` + `RLS`）** | 律所对 **ACID 事务与行级权限隔离** 要求极高。双库分离会引入“业务刚撤销律师授权或替换文书版本，向量库异步延迟导致脏召回/越权泄密”的合规漏洞；单 PG 引擎可在同一事务中原子完成 RLS 过滤 + 结构化条件 + 向量/全文 RRF 融合，且百万级向量内 HNSW P95 仅 `5.91 ms`，完全覆盖中大型律所规模并大幅降低运维复杂度。 |
| **2. 中文全文检索方案** | 在 Docker 镜像中源码编译 `zhparser` / `pg_jieba` C 扩展 | **Python Worker `jieba` 预分词 + PG 内置 `to_tsvector('simple', ...)` + GIN 索引 + `pg_trgm` 兜底** | C 扩展在 PG 17 升级与跨平台（Windows/WSL/Linux）部署中极易出现头文件与词典编译失败；应用层 `jieba` 预分词可动态注入法律专业词典并做中文/阿拉伯数字法条号双写归一化，零 C 编译、100% 可复现。 |
| **3. 跨服务同步与双服务写边界** | Java 上传文书时同步 HTTP 调 Python 解析；Python Agent 直接写 `case_milestones` | **Transactional Outbox + Redis Stream 异步解耦；Java 唯一核心写源 + HITL 提案表隔离** | 同步解析大 PDF 会阻塞事务并造成连接池耗尽，Outbox 同事务落库保证文书版本与索引任务最终一致；禁止 Python AI 裸写核心表，所有 Agent 输出先落 `ai_action_proposals`，经律师审批后由 Java 在 ACID 事务中正式落库，彻底杜绝 AI 幻觉污染法定诉讼时效。 |
| **4. 权限隔离实现层级** | 在 Spring Service / MyBatis XML 中手写 `WHERE` 过滤 | **PostgreSQL `ENABLE + FORCE RLS` + 非特权账号 `lexvault_app` + 事务内 `SET LOCAL`** | 将安全防线从易出错的应用层下沉至数据库内核层；通过重写 `RlsDataSourceTransactionManager.doBegin()` 与 `psycopg3` `async with conn.transaction()` 强制事务级 `SET LOCAL`，事务提交/回滚即自动清空上下文，从机制上杜绝连接池复用串号。 |

---

## 第 2 章 数据库概念结构设计

### 2.1 六大业务域实体抽象与全景 E-R 图

围绕律所“租户人员 → 客户图谱与冲突 → 案件与保密墙 → 不可变卷宗与时态法规 → 工时与不可变财务 → AI 治理与分区审计”全生命周期，系统抽象出 **22 个核心实体** 与 **1 个分析汇总视图**。系统总体概念与逻辑全景如图 2-1 所示。

![图 2-1 LexVault 22 张核心表六大业务域全景 E-R 关系图](./figures/fig2_er_diagram.png)

规范 Mermaid E-R 实体联系模型如下（精确反映 1:N 与 M:N 基数）：

```mermaid
erDiagram
    firms ||--o{ lawyers : "1:N 雇佣执业"
    firms ||--o{ clients : "1:N 维护主体"
    firms ||--o{ cases : "1:N 承接案件"
    clients ||--o{ entity_relations : "1:N 出边(控股/实控)"
    clients ||--o{ entity_relations : "1:N 入边(被控/关联)"
    clients ||--o{ cases : "1:N 委托人/对方当事人"
    cases ||--o{ case_members : "1:N 拆解M:N(RLS核心)"
    lawyers ||--o{ case_members : "1:N 参与承办"
    cases ||--o{ conflict_checks : "1:N 立项审计留痕"
    cases ||--o{ case_milestones : "1:N 诉讼节点与时效"
    cases ||--o{ documents : "1:N 归档卷宗"
    documents ||--o{ document_versions : "1:N 不可变历史版本"
    document_versions ||--o{ document_chunks : "1:N 段落切片与1024维向量"
    statutes ||--o{ statute_versions : "1:N daterange时态版本"
    cases ||--o{ time_entries : "1:N 计费工时"
    lawyers ||--o{ time_entries : "1:N 填报工时"
    cases ||--o{ billing_agreements : "1:N 委托收费协议"
    billing_agreements ||--o{ fee_invoices : "1:N 分阶段开票"
    fee_invoices ||--o{ invoice_allocations : "1:N 拆解M:N核销"
    payment_ledger ||--o{ invoice_allocations : "1:N 资金核销/红冲"
    payment_ledger ||--o| payment_ledger : "0..1 ref_ledger_id红冲溯源"
    cases ||--o{ ai_agent_checkpoints : "1:N Agent状态机断点"
    cases ||--o{ ai_action_proposals : "1:N HITL待审批提案"
    ai_action_proposals ||--o{ case_milestones : "0..N source_proposal_id溯源"
    ai_action_proposals ||--o{ time_entries : "0..N source_proposal_id溯源"
```

### 2.2 核心实体基数与业务语义约束说明

1. **案件与律师的 M:N 授权联系（`case_members`）**：一个案件可由主办律师、协办律师、实习律师共同承办，一名律师可同时办理多起案件。通过关联实体 `case_members` 拆解为两个 1:N 联系，复合主键 `(case_id, lawyer_id)` 直接作为 PostgreSQL RLS 策略的授权判定锚点。
2. **企业关联方的自引用有向图（`entity_relations`）**：`clients` 通过 `from_entity_id` 与 `to_entity_id` 建立带有效起止日期（`valid_from`、`valid_to`）与持股比例（`equity_ratio`）的有向多边关系，支持母子公司、实控人、关联方与担保人多跳穿透，同时允许存在真实商业中的循环持股环路（由递归 CTE 路径数组去重安全终止）。
3. **文书主档—不可变版本—多模切片三级链**：`documents (1:N) document_versions (1:N) document_chunks`，任何修改均生成新版本号并计算 64 位 SHA-256 防篡改指纹，旧版切片置 `is_latest_version = false`，保留历史证据链的同时杜绝旧合同条款污染 RAG 召回。
4. **应收账单与收款流水的 M:N 核销联系（`invoice_allocations`）**：一笔收款可同时核销多张账单，一张大额账单也可分多笔收款核销；同时 `payment_ledger` 自身通过 `ref_ledger_id` 建立红冲冲正自引用，并受部分唯一索引约束每笔原收款最多只能被红冲一次。
5. **AI 提案到正式业务表的单向溯源链**：`ai_action_proposals` 经律师人工审批后，由 Java 业务事务写入 `case_milestones` 或 `time_entries` 并填充可空外键 `source_proposal_id`，使每条 AI 辅助生成的诉讼红线与工时均具备可回溯至原文页码段落的完整审计证据链。

---

## 第 3 章 数据库逻辑结构设计、范式推导与完整数据字典

### 3.1 22 张关系模式逻辑清单

系统全部 22 张核心逻辑表均采用 `UUID` 作为分布式友好主键（避免自增整数暴露律所案件体量与 IDOR 枚举风险），并严格按 6 大业务域组织：

1. **组织与人员域（2 张）**：
   - `firms(firm_id PK, firm_name, license_no UQ, status, created_at)`
   - `lawyers(lawyer_id PK, firm_id FK, bar_no UQ, full_name, email UQ, role, hourly_rate, password_hash, is_active, created_at)`
2. **客户与利益冲突图谱域（3 张）**：
   - `clients(entity_id PK, firm_id FK, entity_type, legal_name, normalized_name, credit_code, is_active_client, created_at)`
   - `entity_relations(relation_id PK, firm_id FK, from_entity_id FK, to_entity_id FK, relation_type, equity_ratio, valid_from, valid_to, created_at)`
   - `conflict_checks(check_id PK, firm_id FK, case_id FK NULL, applicant_lawyer_id FK, client_entity_id FK, opponent_entity_id FK, result_status, hit_paths_json, checked_at)`
3. **案件、保密墙与诉讼节点域（3 张）**：
   - `cases(case_id PK, firm_id FK, case_no UQ, title, case_type, client_entity_id FK, opponent_entity_id FK, lead_lawyer_id FK, is_confidential, status, opened_at, closed_at)` **[FORCE RLS]**
   - `case_members(case_id PK/FK, lawyer_id PK/FK, firm_id FK, member_role, can_view_finance, granted_at)` **[FORCE RLS]**
   - `case_milestones(milestone_id PK, firm_id FK, case_id FK, stage_name, title, due_date, priority, status, source_proposal_id FK NULL, completed_at, created_at)` **[FORCE RLS]**
4. **不可变文书、时态法规与多模检索域（5 张）**：
   - `documents(doc_id PK, firm_id FK, case_id FK, doc_category, title, current_version_no, created_by FK, created_at)` **[FORCE RLS]**
   - `document_versions(version_id PK, firm_id FK, doc_id FK, case_id FK, version_no, file_name, storage_uri, sha256_hash, index_status, uploaded_by FK, created_at)` **[FORCE RLS, UQ(doc_id, version_no)]**
   - `document_chunks(chunk_id PK, firm_id FK, case_id FK, doc_id FK, version_id FK, is_latest_version, page_no, para_index, raw_content, segmented_text, segmented_tsv GENERATED, embedding vector(1024), metadata, created_at)` **[FORCE RLS, UQ(version_id, page_no, para_index)]**
   - `statutes(statute_id PK, law_name, law_code UQ, category, issuing_authority, created_at)`
   - `statute_versions(statute_ver_id PK, statute_id FK, version_tag, article_no, effective_period daterange, is_repealed, content, segmented_text, segmented_tsv GENERATED, embedding vector(1024), created_at)` **[EXCLUDE GiST]**
5. **工时计费与不可变红冲账务域（5 张）**：
   - `time_entries(entry_id PK, firm_id FK, case_id FK, lawyer_id FK, work_date, billable_hours, rate_snapshot, description, approval_status, source_proposal_id FK NULL, created_at)` **[FORCE RLS]**
   - `billing_agreements(agreement_id PK, firm_id FK, case_id FK, billing_mode, contract_amount, terms_json, signed_at, created_at)`
   - `fee_invoices(invoice_id PK, firm_id FK, case_id FK, agreement_id FK, invoice_no UQ, total_amount, paid_amount, status, due_date, issued_at)` **[CHECK 0 <= paid_amount <= total_amount]**
   - `payment_ledger(ledger_id PK, firm_id FK, case_id FK, idempotency_key UQ, entry_type, amount, ref_ledger_id FK NULL, remark, received_at, operator_id FK)` **[触发器禁 UPDATE/DELETE]**
   - `invoice_allocations(allocation_id PK, firm_id FK, ledger_id FK, invoice_id FK, allocated_amount, allocated_at)`
6. **AI 工程治理、Outbox 与分区审计域（4 张 + 1 无锁物化视图）**：
   - `outbox_events(event_id PK, firm_id FK, aggregate_type, aggregate_id, event_type, payload, status, retry_count, last_error, created_at, processed_at)`
   - `ai_agent_checkpoints(checkpoint_id PK, firm_id FK, session_id, case_id FK, lawyer_id FK, step_no, node_name, state_json, created_at)` **[FORCE RLS, UQ(session_id, step_no)]**
   - `ai_action_proposals(proposal_id PK, firm_id FK, case_id FK, session_id, proposal_type, title, structured_payload, citations_json, status, reviewed_by FK NULL, reviewed_at, created_at)` **[FORCE RLS]**
   - `audit_trace_logs(log_id PK, created_at PK, firm_id, lawyer_id, event_category, sql_or_action, latency_ms, token_in, token_out, cache_hit, detail_json)` **[PARTITION BY RANGE (created_at)]**
   - 物化视图 `mv_firm_kpi_summary(firm_id, lawyer_id, full_name, role, hourly_rate, active_case_count, billed_hours, total_contract_amount, total_invoiced_amount, total_collected_amount, collection_rate_pct, total_ai_tokens)` **[UQ(firm_id, lawyer_id)]**

### 3.2 关系规范化（1NF → 2NF → 3NF）严格推导与 4 处刻意反范式论证

#### 3.2.1 范式推导证明
- **满足第一范式（1NF）**：所有 22 张表的关系属性均保持原子性，不存在多值列或重复组（如案件的多个承办律师拆至 `case_members`，一笔收款核销多张账单拆至 `invoice_allocations`，一篇文书的多个历史版本与段落拆至 `document_versions` 与 `document_chunks`；仅对半结构化非关系审计负载如 `hit_paths_json`、`structured_payload`、`detail_json` 采用 PostgreSQL 原生 `JSONB` 表达）。
- **满足第二范式（2NF）**：绝大多数业务表采用单列代理主键（`UUID`），天然消除非主属性对码的部分函数依赖；对复合主键表 `case_members(case_id, lawyer_id)`，其非主属性 `member_role`、`can_view_finance`、`granted_at` 均完全函数依赖于 `(case_id, lawyer_id)` 组合（某律师在某特定案件中的角色与财务可见权限）；对分区表 `audit_trace_logs(log_id, created_at)`，所有审计属性完全依赖于本次审计事件本身。
- **主体满足第三范式（3NF）**：消除非主属性对主键的传递函数依赖。例如：
  - `cases` 仅存储 `client_entity_id` 与 `opponent_entity_id` 外键，不冗余存储客户工商名称或信用代码，避免客户更名产生更新异常；
  - `fee_invoices` 与 `payment_ledger` 各自独立存储单据与资金实体，通过 `invoice_allocations` 关联，避免将账单信息冗余进资金流水引发修改异常；
  - `statutes`（法律主档）与 `statute_versions`（具体条文时态版本）分离，避免同一部法律的发布机关与分类在每条修订版本中重复存储。

#### 3.2.2 面向企业级合规与高性能的 4 处“刻意反范式”工程权衡

在严格满足 3NF 消除更新异常的基础上，系统针对**法律财务合规刚性**与**20 万/50 万级查询性能**，刻意引入 4 处受控反范式设计，并全部通过约束或原子事务保证一致性：

| 序号 | 反范式字段 / 对象 | 违反 3NF 的形式 | 工程与合规动因 | 一致性保障机制 |
| :---: | :--- | :--- | :--- | :--- |
| **1** | `time_entries.rate_snapshot` | 表面上由 `lawyer_id → hourly_rate` 传递决定 | **财务历史冻结刚性**：律师晋升后 `lawyers.hourly_rate` 会上调（如 ¥1,200 → ¥1,800），若动态关联将污染过去已开票的历史工时账单。 | 仅在 `INSERT` 时从 `lawyers.hourly_rate` 快照写入，此后不可随律师涨薪变动。 |
| **2** | `document_chunks.firm_id / case_id` 与 `document_versions.case_id` | 可经 `version_id → doc_id → case_id → firm_id` 传递推导 | **20 万级 RLS 零多表 Join 下推**：若 RLS 策略在每条向量切片上做三层回表 Join，20 万行检索延迟将恶化数十倍；冗余 `firm_id, case_id` 后，`V008` 可直接基于 `(case_id, is_latest_version)` 索引执行 Semi-Join 下推，实测延迟降至 `3.89 ms`。 | 外键约束 + Java/Worker 不可变写入（文书归属案件终身不变，零更新异常）。 |
| **3** | `fee_invoices.paid_amount` | 可由 `SUM(invoice_allocations.allocated_amount)` 派生计算 | **高并发防超核行锁锚点**：将已付总额物化在账单行并叠加 `CHECK (paid_amount >= 0 AND paid_amount <= total_amount)`，配合 `SELECT ... FOR UPDATE` 单行锁即可原子阻断超额核销。 | 仅允许经 `sp_allocate_payment()` 与 `sp_reverse_payment()` 两个存储过程在同事务内同步维护，实验 3 验证全库 15,001 张账单差额严格为 `¥0.00`。 |
| **4** | `mv_firm_kpi_summary`（无锁物化视图） | 预聚合 5 张业务表的统计派生结果 | **消除 OLAP 拖慢 OLTP**：5 表实时聚合平均耗时 `49.85 ms`，读取物化视图仅 `0.36 ms`（**138.5x 加速**），且建唯一索引支持 `REFRESH MATERIALIZED VIEW CONCURRENTLY`（165.27 ms 无锁刷新，不阻塞前台业务读写）。 | 独立运维任务定时无锁刷新，前台看板显式展示统计口径与刷新时间戳。 |

### 3.3 22 张核心表完整数据字典汇总

系统通过 `database/scripts/export_data_dictionary.py` 直接连接运行态 PostgreSQL 17 系统目录（`information_schema` 与 `pg_catalog`）实时导出零误差数据字典，完整 379 行字段/类型/默认值/约束/索引清单见权威交付文件 **`docs/05_数据库数据字典_自动导出.md`**。表 3-1 为全部 22 张表与 1 个物化视图的物理与安全属性总览：

| 序号 | 表名 | 业务域 | 物理类型 | RLS 策略 | 满载实测行数（Sprint 5） | 核心约束 / 索引亮点 |
| :---: | :--- | :--- | :---: | :---: | ---: | :--- |
| 1 | `firms` | 组织租户 | 普通表 | — | 1 | `license_no UNIQUE` |
| 2 | `lawyers` | 组织租户 | 普通表 | — | 15 | `bar_no/email UNIQUE`、BCrypt 哈希、`hourly_rate > 0` |
| 3 | `clients` | 客户图谱 | 普通表 | — | 5,009 | `idx_clients_firm_name_trgm` (`GIN gin_trgm_ops`) |
| 4 | `entity_relations` | 客户图谱 | 普通表 | — | 12,003 | `CHECK (from_entity_id <> to_entity_id)`、双向邻接 B-Tree |
| 5 | `conflict_checks` | 客户图谱 | 普通表 | — | 2+ | `hit_paths_json JSONB` 记录多跳路径与脱敏标识 |
| 6 | `cases` | 案件隔离 | 普通表 | **FORCE RLS** | 10,002 | `case_no UNIQUE`、`is_confidential` 保密墙开关 |
| 7 | `case_members` | 案件隔离 | 普通表 | **FORCE RLS** | 10,003 | `PK (case_id, lawyer_id)`、`idx_case_members_lawyer_case` |
| 8 | `case_milestones` | 案件隔离 | 普通表 | **FORCE RLS** | 4+ | `source_proposal_id FK`（HITL 溯源）、`(case_id, due_date)` |
| 9 | `documents` | 文书检索 | 普通表 | **FORCE RLS** | 10,002 | `current_version_no` 版本指针 |
| 10 | `document_versions` | 文书检索 | 普通表 | **FORCE RLS** | 10,002 | `UQ (doc_id, version_no)`、`sha256_hash CHAR(64)` |
| 11 | `document_chunks` | 文书检索 | 普通表 | **FORCE RLS** | **200,002** | **1024 维 HNSW (1,563 MB)** + GIN `tsvector` + GIN `trgm` + `UQ(version_id, page_no, para_index)` |
| 12 | `statutes` | 时态法规 | 普通表 | 公共只读 | 4 | `law_code UNIQUE` |
| 13 | `statute_versions` | 时态法规 | 普通表 | 公共只读 | 35 | **`EXCLUDE USING gist` 防生效日期重叠** + 1024 维 HNSW + GIN |
| 14 | `time_entries` | 工时财务 | 普通表 | **FORCE RLS** | 50,001 | `rate_snapshot` 反范式快照、`billable_hours > 0` |
| 15 | `billing_agreements` | 工时财务 | 普通表 | — | 10,001 | `HOURLY / FIXED_STAGE / CONTINGENCY` |
| 16 | `fee_invoices` | 工时财务 | 普通表 | — | 15,001 | **`CHECK (paid_amount >= 0 AND paid_amount <= total_amount)`** |
| 17 | `payment_ledger` | 工时财务 | 普通表 | — | 15,000 | `idempotency_key UNIQUE` + **部分唯一索引防二次红冲** + **禁改触发器** |
| 18 | `invoice_allocations` | 工时财务 | 普通表 | — | 15,000 | 收款/红冲与账单 M:N 核销明细 |
| 19 | `outbox_events` | AI 治理 | 普通表 | — | 动态 | `(status, created_at) WHERE status IN ('NEW','SENT')` 部分索引 |
| 20 | `ai_agent_checkpoints` | AI 治理 | 普通表 | **FORCE RLS** | 动态 | `UQ (session_id, step_no)` 支持断点恢复 |
| 21 | `ai_action_proposals` | AI 治理 | 普通表 | **FORCE RLS** | 动态 | HITL 待审批提案表，阻断 AI 直写核心表 |
| 22 | `audit_trace_logs` | 安全审计 | **Range 分区主表** | — | **500,002** | 按月预建 15 个子分区 + `idx_audit_firm_time (firm_id, created_at DESC)` |
| MV | `mv_firm_kpi_summary` | 分析看板 | **物化视图** | 只读视图 | 15 | `UNIQUE (firm_id, lawyer_id)` 支持 `CONCURRENTLY` 无锁刷新 |

---

## 第 4 章 数据库物理结构设计与核心数据库对象实现

### 4.1 物理存储引擎调优与版本化迁移体系

所有数据库结构变更严格收敛在 `database/migrations/V001`~`V008` 八个版本化 SQL 脚本中，通过跨平台迁移器 `database/scripts/migrate.py` 实现空库一键重建。基础设施编排文件 `infra/docker-compose.yml` 采用纯命名卷（规避 Windows UNC 挂载锁表缺陷），并基于 Sprint 5 20 万 1024 维并行构建 HNSW 索引的实测调优经验，显式配置 **`shm_size: 2gb`**（默认 Docker `/dev/shm` 仅 64 MB 会在并行建索引时触发 `DiskFull: could not resize shared memory segment`），配合会话级 `maintenance_work_mem = '1GB'` 与 `max_parallel_maintenance_workers = 4`，实现 20 万 1024 维 HNSW 索引（**1,563 MB**）仅 **41.25 秒** 一次构建完成。

| 迁移脚本 | 核心数据库对象与职责 |
| :--- | :--- |
| `V001__extensions_and_core_org.sql` | 安装 `vector` / `pg_trgm` / `btree_gist` / `pgcrypto` 四大扩展；幂等创建非特权应用账号 `lexvault_app`（`NOSUPERUSER NOBYPASSRLS`）；构建 `firms` / `lawyers` / `clients` / `entity_relations` |
| `V002__cases_conflicts_and_milestones.sql` | 构建 `cases` / `case_members` / `conflict_checks` / `case_milestones` 及防自冲突约束 |
| `V003__documents_statutes_and_vectors.sql` | 构建文书与时态法规 5 表、`GENERATED ALWAYS AS (to_tsvector('simple', segmented_text)) STORED`、`btree_gist` 不重叠排除约束、1024 维 HNSW 索引 |
| `V004__finance_ai_outbox_and_partitions.sql` | 构建财务 5 表与 AI/Outbox/审计 4 表、防二次红冲部分唯一索引 `uq_payment_ledger_single_reversal`、15 个按月子分区、`mv_firm_kpi_summary` 无锁物化视图 |
| `V005__rls_chinese_wall_policies.sql` | 在 9 张敏感业务与 AI 表上开启 `ENABLE + FORCE ROW LEVEL SECURITY` 与 Fail-Closed 策略 |
| `V006__stored_procedures_and_triggers.sql` | 实现 5 大硬核数据库对象：不可变账务触发器、递归冲突立项存储过程、收款核销存储过程、错账红冲存储过程、时态混合检索 RRF 函数 |
| `V007__grants_and_least_privilege.sql` | 对 `lexvault_app` 执行最小权限授权，显式 `REVOKE UPDATE, DELETE ON payment_ledger, audit_trace_logs` |
| `V008__sprint5_scale_perf_tuning.sql` | 满载压测调优：将 6 张核心表 RLS 策略内联为可 Semi-Join 下推的 `EXISTS`、重写 `hybrid_legal_search()` 消除 20 万行全表扫、新增 5 个时间序覆盖索引 |

### 4.2 多模索引全景矩阵与物理空间开销

基于 20 万切片 + 50 万分区日志满载库实测，系统在 PostgreSQL 17 内协同使用 **5 类物理索引引擎**：

| 索引引擎类型 | 代表索引名称 | 目标表与列 | 实测物理大小 | 解决的核心查询场景 |
| :--- | :--- | :--- | :---: | :--- |
| **HNSW (`pgvector`)** | `idx_chunks_embedding_hnsw` | `document_chunks (embedding vector_cosine_ops)` (`m=16, ef_c=64`) | **1,563 MB** | 20 万 1024 维高维语义近似近邻检索（P95 `5.91 ms`，96.69x 加速） |
| **GIN (`tsvector`)** | `idx_chunks_tsv_gin` | `document_chunks (segmented_tsv)` | **20 MB** | `jieba` 预分词后的法律精确词项/法条号全文倒排检索 |
| **GIN (`pg_trgm`)** | `idx_chunks_raw_trgm` / `idx_clients_firm_name_trgm` | `raw_content` / `normalized_name` | **70 MB** / `<1 MB` | 企业名称变体模糊查重（`12.88 ms → 1.19 ms`，10.82x 加速） |
| **GiST (`btree_gist`)** | `excl_statute_no_overlap` | `statute_versions (statute_id, article_no, effective_period)` | `<1 MB` | 强制同一法条生效日期区间零重叠 + `@>` 时态点查询加速 |
| **B-Tree（复合/部分）** | `idx_audit_firm_time`、`idx_chunks_case_latest`、`uq_payment_ledger_single_reversal` | 多张核心表 | `3.4~17 MB` | 50 万日志 Top-40 亚毫秒分页（`0.268 ms`）、单案最新切片定位、防二次红冲 |

### 4.3 核心数据库对象源码精讲

#### 4.3.1 内核级 RLS 法律防火墙与 V008 Semi-Join 内联优化（`V005` + `V008`）
运行期账号 `lexvault_app` 严格遵循 `NOSUPERUSER NOBYPASSRLS`，所有敏感表均执行 `ENABLE` 与 `FORCE ROW LEVEL SECURITY`。若事务未注入 `SET LOCAL app.current_firm_id`，辅助函数 `app_current_firm_id()` 返回 `NULL`，比较 `firm_id = NULL` 恒为假，天然实现 **Fail-Closed（默认全拒绝）**。在 Sprint 5 20 万行满载调优（`V008`）中，我们将原函数调用内联为显式 `EXISTS`，使优化器将其重写为高效 Semi-Join：

```sql
ALTER TABLE document_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE document_chunks FORCE ROW LEVEL SECURITY;

CREATE POLICY rls_document_chunks_wall ON document_chunks
FOR ALL
USING (
    firm_id = app_current_firm_id()
    AND EXISTS (
        SELECT 1 FROM case_members cm
        WHERE cm.case_id = document_chunks.case_id
          AND cm.firm_id = app_current_firm_id()
          AND cm.lawyer_id = app_current_lawyer_id()
    )
)
WITH CHECK (
    firm_id = app_current_firm_id()
    AND EXISTS (
        SELECT 1 FROM case_members cm
        WHERE cm.case_id = document_chunks.case_id
          AND cm.firm_id = app_current_firm_id()
          AND cm.lawyer_id = app_current_lawyer_id()
    )
);
```

#### 4.3.2 递归关联方利益冲突核查与事务咨询锁（`V006`）
`sp_check_and_create_case_conflict_safe()` 采用 `SECURITY DEFINER` + `SET search_path = public, pg_temp`，以破解“全所冲突排查 vs 绝密案不可见”悖论：
1. **防租户伪造校验**：校验 `app_current_firm_id()` / `app_current_lawyer_id()` 与入参一致；
2. **有序对事务咨询锁**：以 `LEAST(client, opponent) || ':' || GREATEST(client, opponent)` 哈希生成唯一锁键并调用 `pg_advisory_xact_lock()`，在序列化对立双方并发立项的同时，从数学上消除交叉顺序加锁引发的死锁；
3. **双向 3 跳 `WITH RECURSIVE` + 环路防护**：通过 `og.depth < 3 AND NOT (next_ent.entity_id = ANY(og.path_ids))` 安全穿透循环持股图；
4. **绝密案标题自动脱敏**：`CASE WHEN cs.is_confidential THEN '[绝密案件-按保密墙脱敏]' ELSE cs.title END`，既阻断冲突又守住保密墙底线。

#### 4.3.3 时态不重叠排除约束与 V008 单 SQL RRF 混合检索（`V003` + `V008`）
法条时态表通过 `btree_gist` 排除约束在引擎层杜绝同一法条生效期冲突：

```sql
CONSTRAINT excl_statute_no_overlap EXCLUDE USING gist (
    statute_id WITH =,
    article_no WITH =,
    effective_period WITH &&
)
```

`hybrid_legal_search()` 声明为 `SECURITY INVOKER`（严格继承调用方 RLS 权限），事务内执行 `PERFORM set_config('hnsw.iterative_scan', 'strict_order', true)` 防止过滤条件下 HNSW 过度过滤，并在单条 SQL 中通过 `authorized_cases` + `candidate_chunks MATERIALIZED`、`FULL OUTER JOIN` 与倒数排名融合公式 $\text{RRF}(d) = \frac{1}{60 + r_{\text{fts}}(d)} + \frac{1}{60 + r_{\text{vec}}(d)}$ 统一融合案件卷宗与在 `p_as_of_date` 生效的法规条文（`sv.effective_period @> p_as_of_date`）。

#### 4.3.4 并发收款核销与不可变红冲存储过程（`V006`）
- **双层不可篡改防线**：权限层 `REVOKE UPDATE, DELETE ON payment_ledger FROM lexvault_app`，引擎层叠加 `BEFORE UPDATE OR DELETE` 触发器 `trg_payment_ledger_immutable` 抛出 `AUDIT_VIOLATION (P0001)`，确保即便是高权账号也无法物理篡改已入账流水。
- **并发防超核与幂等性（`sp_allocate_payment`）**：先查 `idempotency_key` 幂等返回；未命中则对目标账单执行 `SELECT ... FROM fee_invoices WHERE invoice_id = p_invoice_id FOR UPDATE` 加行级排他锁，校验 `paid_amount + p_amount <= total_amount`（超额抛出 `OVERPAYMENT_BLOCKED`），再原子写入 `payment_ledger`、`invoice_allocations` 并更新 `fee_invoices`。
- **错账红冲防二次冲正（`sp_reverse_payment`）**：先锁原账单与原流水，受部分唯一索引 `CREATE UNIQUE INDEX uq_payment_ledger_single_reversal ON payment_ledger (ref_ledger_id) WHERE entry_type = 'REVERSAL_RED_INK' AND ref_ledger_id IS NOT NULL` 强制保护，生成负向 `REVERSAL_RED_INK` 流水与负向核销明细并精准回退账单已付金额与状态。

---

## 第 5 章 全栈应用系统设计与实现

### 5.1 总体架构与双服务写边界

系统采用前后端分离与“强事务 Java + 智能异步 Python”双服务协同架构，总体架构如图 5-1 所示。

![图 5-1 LexVault 总体技术架构与双服务写边界](./figures/fig1_system_architecture.png)

为兼顾企业级账务严谨性与 AI 生态效率，系统以硬性工程红线划定双服务职责边界：
- **Java 核心业务服务（`services/core-java`，Spring Boot 3.4.3 + MyBatis 3.0.4 + JDK 21，端口 `8080`）**：唯一拥有对 `cases`、`case_members`、`case_milestones`、`documents`、`document_versions`、`time_entries`、`billing_agreements`、`fee_invoices`、`payment_ledger`、`invoice_allocations`、`outbox_events` 的写权限；暴露 28+ 个 OpenAPI 3.0 REST 接口。
- **Python AI 与评测服务（`services/ai-python`，FastAPI + `psycopg3` + `jieba` + `PyMuPDF`/`python-docx`，端口 `8000`）**：仅写 `document_chunks`、`ai_agent_checkpoints`、`ai_action_proposals` 与 `audit_trace_logs`；启动时主动自检数据库账号 `rolsuper = false` 且 `rolbypassrls = false`，违规直接拒绝启动。

### 5.2 关键中间件与工程闭环实现

1. **连接池零串号事务级 RLS 注入机制**  
   - **Java 端**：自定义 `RlsDataSourceTransactionManager` 重写 `doBegin()`，在每次 `@Transactional` 获取 HikariCP 物理连接并开启数据库事务的第一时间，原子执行 `SELECT set_config('app.current_firm_id', ?, true), set_config('app.current_lawyer_id', ?, true), set_config('app.current_role', ?, true)`（等价 `SET LOCAL`），绕开 Spring AOP 同类自调用失效陷阱，并由 8 线程复用 4 连接集成测试（`J02`）验证 0% 串号。
   - **Python 端**：`DatabaseManager.rls_transaction()` 在 `async with pool.connection() as conn, conn.transaction():` 内部强制执行三参数 `set_config(..., true)`，并由 12 并发复用 3 连接测试（`P02`）及 100 并发复用 5 连接压测验证 0 串号。
2. **Transactional Outbox → Redis Stream 跨服务文书向量化管线**  
   - 律师在前端上传 `.pdf` / `.docx` 后，Java 在单一 ACID 事务内完成：计算 64 位 SHA-256 指纹 → 落盘 `storage/` → 写入 `document_versions (index_status='PENDING')` → 将旧版切片置 `is_latest_version = false` → 写入 `outbox_events`。
   - `OutboxRelayService` 基于 `FOR UPDATE SKIP LOCKED` 推送事件至 Redis Stream `lexvault:doc_events`；Python `DocumentIngestWorker` 以消费组 `lexvault_ingest_group` 消费，调用 `PyMuPDF`/`python-docx` 按 `(page_no, para_index)` 切分、`jieba` 预分词与 1024 维向量化，利用 `UNIQUE (version_id, page_no, para_index)` + `ON CONFLICT DO NOTHING` 实现幂等落库并回写 `INDEXED` / `DONE`。
3. **时态混合 Legal RAG、两级语义缓存与引用守卫（Citation Guardrail）**  
   - 检索前先查 Redis 两级语义缓存（归一化精确 Hash + 向量余弦 `>= 0.94` 近邻命中），且缓存 Key 严格按公共法规 `(pub:as_of_date)` 与私有案件 `(case:firm_id:lawyer_id:case_id:as_of_date)` 作用域隔离，杜绝缓存穿透 RLS。
   - 缓存未命中时调用 PostgreSQL `hybrid_legal_search()` + 领域 Rerank，并通过 **Citation Guardrail** 核验 LLM 输出的每个角标是否真实存在于本次候选集，100% 拦截/剥离幻觉引用；流式 SSE 依次推送 `citations` → `delta` → `done` → `trace`。
4. **4 步 PostgreSQL Checkpoint 办案审查 HITL Agent**  
   - 状态机依次执行 `LOAD_CASE_CONTEXT` → `RETRIEVE_EVIDENCE_AND_STATUTES` → `ANALYZE_RISKS_AND_DEADLINES` → `PERSIST_HITL_PROPOSALS`，每步落库 `ai_agent_checkpoints` 支持页面刷新无损恢复；最终生成经 Pydantic 严格校验的 3 类提案（`CONTRACT_RISK_FLAG` / `ADD_MILESTONE` / `DRAFT_TIME_ENTRY`）写入 `ai_action_proposals (status='PENDING')`，由律师人工审批后调用 Java `POST /api/v1/proposals/{id}/approve` 原子落库。
5. **React 19 五大工作台与 `Engine X-Ray` 数据库引擎透视抽屉**  
   - 前端基于 React 19 + TypeScript 5.9 + Tailwind CSS v4 + `@xyflow/react` + `ECharts 5` 打造“Chambers & Steel”专业律所视觉界面；全局 HTTP/SSE 拦截器自动解码 Java/Python 同构的 Base64 UTF-8 `X-Engine-Trace` 响应头与 SSE `event: trace`，实时流入右下角可展开的 **`Engine X-Ray`** 工程遥测终端，让数据库内核每一次 RLS 注入、索引路径、存储过程执行与缓存命中都直观可见。

---

## 第 6 章 海量数据构建与 4 组硬核量化实验深度分析

### 6.1 三层海量数据金字塔构建实测（`benchmarks/seed_scale_data.py`）

为避免“几十条玩具数据”掩盖真实生产性能问题，系统严格按照 `docs/03_海量数据构建与合成方案.md` 实现三层数据金字塔一键灌库脚本（支持 `--reset-scale` 幂等重跑且零破坏 S001 金标准演示数据与账号），在本地 Docker PostgreSQL 17 环境下全量灌库 **84 万+ 核心记录仅耗时 84.76 秒**（表 6-1）：

| 数据层 | 核心表 | 灌库后实测行数 | 数据构造策略与真实分布特征 | 耗时 |
| :---: | :--- | ---: | :--- | :---: |
| **L1 金标准层** | `statutes` / `statute_versions` | 4 / 35 | 4 部高频法规（含 2018 vs 2023《公司法》3 组完整时态对照）+ 2 条演示案核心切片 | 0.47 s |
| **L2 业务图谱层** | `lawyers` / `clients` / `entity_relations` | 15 / 5,009 / 12,003 | 5,000 合成企业注入 25 组 `pg_trgm` 近似变体名；12,000 股权边含 200 条 3~4 跳链与 **10 组循环持股环路** | 0.35 s |
| **L2 案件财务层** | `cases` / `time_entries` / `fee_invoices` / `payment_ledger` | 10,002 / 50,001 / 15,001 / 15,000 | 10% 开启绝密保密墙；13,500 笔收款 + 1,500 笔红冲；**全库 15,001 张账单借贷守恒差额 0 笔** | 1.99 s |
| **L3 多模向量层** | `document_chunks`（1024 维） | **200,002** | 基于 37 条 L1 真实语义锚点按 Zipf 分布叠加高斯微扰 $\mathcal{N}(0,\sigma^2 I)$（$\sigma\in[0.02,0.08]$）后 L2 归一化，先 `BINARY COPY` 灌库再建索引 | COPY 13.47 s<br/>GIN 12.69 s<br/>HNSW **41.25 s** |
| **L3 时序分区层** | `audit_trace_logs`（15 子分区） | **500,002** | 库内 `generate_series` 均匀分布于 `2026_01`~`2026_12` 共 12 个月分区（单月约 4.1~4.5 万行） | 3.62 s |
| **收尾维护** | `VACUUM ANALYZE` + 无锁 MV 刷新 | — | 更新全库统计信息并 `CONCURRENTLY` 刷新 `mv_firm_kpi_summary` | 10.44 s |
| **总计** | **22 表全量满载基准库** | **~84 万核心记录** | 实测工件：`benchmarks/results/seed_scale_summary.json` | **84.76 s** |

---

### 6.2 实验 1：20 万向量索引调优、50 万分区裁剪与 OLTP 索引基准

#### 6.2.1 实验假设与配置
- **假设**：① 在 20 万条 1024 维向量规模下，HNSW 可在损失极小近似召回的前提下实现近百倍于精确扫描的延迟压缩；② 50 万条按月 Range 分区审计日志开启分区裁剪（`enable_partition_pruning = on`）可将单月聚合的共享内存页扫描降低 ~90%；③ `pg_trgm` GIN、带环路防护的 3 跳递归与无锁物化视图均可实现数量级加速。
- **配置**：PostgreSQL 17.12（`pgvector 0.8.7`，`shm_size: 2gb`），25 组真实法律语义查询向量（Top-10），Exact Parallel Seq Scan 作为 Ground Truth；IVFFlat（`lists=400`）在隔离回滚事务中构建并实测，避免污染生产索引。

#### 6.2.2 实测结果数据与图表

![图 6-1 实验 1A：20 万条 1024 维文档切片向量索引参数调优实测](./figures/fig3_exp1_vector_hnsw.png)

| 检索方案（200,002 条 1024 维向量 Top-10） | 参数配置 | Recall@10 | Avg (ms) | P50 (ms) | P95 (ms) | P99 (ms) | 索引体积 | 相对 Exact P95 加速比 |
| :--- | :--- | :---: | ---: | ---: | ---: | ---: | :---: | :---: |
| Exact 全表并行精确扫描 | Ground Truth | 100.0% | 438.58 | 429.52 | 571.46 | 586.09 | 0 MB | 1.00x |
| HNSW (`ef_search=20`) | `m=16, ef_c=64` | 73.6% | 5.07 | 5.18 | 6.84 | 6.98 | 1,562.5 MB | 83.55x |
| HNSW (`ef_search=40`) | `m=16, ef_c=64` | 82.8% | 4.48 | 4.40 | 6.46 | 8.00 | 1,562.5 MB | 88.46x |
| **HNSW (`ef_search=64` · 生产推荐)** | `m=16, ef_c=64` | **83.2%** | **4.11** | **3.81** | **5.91** | **6.13** | **1,562.5 MB** | **96.69x** |
| HNSW (`ef_search=128`) | `m=16, ef_c=64` | **87.6%** | 6.09 | 5.84 | 8.87 | 13.01 | 1,562.5 MB | 64.43x |
| IVFFlat (`probes=5`) | `lists=400` | 100.0% | 30.22 | 24.24 | 66.04 | 99.85 | 1,565.6 MB | 8.65x |
| IVFFlat (`probes=10`) | `lists=400` | 100.0% | 27.51 | 19.92 | 48.16 | 118.55 | 1,565.6 MB | 11.87x |
| IVFFlat (`probes=20`) | `lists=400` | 100.0% | 32.46 | 23.47 | 50.34 | 120.38 | 1,565.6 MB | 11.35x |

![图 6-2 实验 1B & 1C：50 万按月分区裁剪与核心 OLTP 索引/物化视图性能基准](./figures/fig4_exp1_partition_oltp.png)

- **50 万审计分区裁剪**：关闭裁剪扫描全部 15 个分区，消耗 **`10,645` Shared Hit Blocks**（Avg `28.06 ms`）；开启裁剪后规划器直接定位唯一分区 `audit_trace_logs_2026_06`，仅读取 **`936` Blocks**（Avg **`11.48 ms`**），**I/O 块减少 91.21%，查询提速 2.44x**。
- **企业级 OLTP 索引与物化视图**：5,009 客户模糊查重启用 `pg_trgm` GIN 后从 `12.88 ms` 降至 **`1.19 ms`（10.82x）**；12,003 边 3 跳冲突递归（含 10 组循环持股环路）平均 **`1.94 ms`**（P95 `2.75 ms`），**10/10 环路安全终止**；合伙人 KPI 看板从 5 表实时关联 `49.85 ms` 降至无锁物化视图 **`0.36 ms`（138.5x，并发刷新耗时 `165.27 ms`）**。

#### 6.2.3 底层原理归因与关键数据库内核发现
1. **`EXPLAIN (ANALYZE, BUFFERS)` 物理 I/O 本质差异**：Exact Parallel Seq Scan 需对 20 万条 1024 维 float32 向量做全量余弦距离计算与 `top-N heapsort`，实测消耗 **`906,841` 个 8 KB 缓冲页**（`hit=731,902 + read=174,939`）；而 HNSW 多层导航小世界图以 $O(\log N)$ 贪心跃迁定位候选邻域，仅访问 **`1,213` 个缓冲页（I/O 骤降 99.87%）**。
2. **IVFFlat 在聚类语料下 Recall=100% 但尾延迟恶化的原因**：本实验 L3 语料围绕 37 个法律语义锚点聚类生成，IVFFlat（`lists=400`）倒排桶恰好紧密包裹簇心，因此 `probes=5` 即达到 100% 召回；但由于 Zipf 热门簇倒排列表极长，扫描单个大桶仍需读取 `14,293` 缓冲页，P99 飙升至 `120.38 ms`，远逊于 HNSW（`6.13 ms`）。
3. **优化器深度坑发现——Prepared Statement Generic Plan 退化**：压测初期发现 `psycopg3` 默认在第 6 次执行同一 SQL 自动切换 PostgreSQL Generic Plan 后，由于参数 `$1::vector` 未知导致优化器低估 HNSW 收益，`ORDER BY embedding <=> $1 LIMIT 10` 从 `6.67 ms` 退化回 `400 ms+` `Parallel Seq Scan`！通过显式关闭自动 Generic Plan（`prepare=False` / `plan_cache_mode = force_custom_plan`），执行计划 100% 稳定锁定 `Index Scan using idx_chunks_embedding_hnsw`。
4. **生产调优建议**：在线法律 RAG 统一采用 **HNSW（`m=16, ef_construction=64, ef_search=64`）+ `hnsw.iterative_scan = strict_order`**，在 `< 6 ms` P95 延迟内兼顾高召回，并通过外层 RRF 与 Rerank 弥补近似检索误差。

---

### 6.3 实战慢查询诊断案例：`V008` 内核调优实现 217x / 228x 提速

在 20 万切片与 50 万分区日志满载灌库后，系统暴露出两处真实的规模化性能退化，项目组通过 `EXPLAIN (ANALYZE, BUFFERS)` 定位根因并落盘迁移脚本 **`V008__sprint5_scale_perf_tuning.sql`**，实测调优收益如图 6-3 所示：

![图 6-3 V008 满载内核慢查询诊断与 EXPLAIN ANALYZE 调优前后对比](./figures/fig5_v008_perf_tuning.png)

1. **案例一：`hybrid_legal_search()` 20 万行满载延迟 `844.70 ms → 3.89 ms`（217x 加速）**
   - **根因诊断**：① `V005` 的 RLS 策略调用 SQL 封装函数 `app_is_case_member(case_id)`，在复杂 CTE 下阻断了 PostgreSQL 优化器的 Semi-Join 下推；② 原 `fused_chunks` 写法为 `document_chunks LEFT JOIN fts_chunks LEFT JOIN vec_chunks WHERE ... IS NOT NULL`，强制扫描全部 20 万行 `document_chunks` 并逐行校验 RLS。
   - **优化方案**：在 `V008` 中将 6 张核心表的 RLS 策略直接内联为 `EXISTS (SELECT 1 FROM case_members ...)`，解锁索引 Semi-Join；同时重写 `hybrid_legal_search()` 为 `authorized_cases MATERIALIZED` → 经 `(case_id, is_latest_version)` 索引精准锁定 `candidate_chunks MATERIALIZED` → 对 `fts_chunks` 与 `vec_chunks` 执行 `FULL OUTER JOIN` 后按主键回表。实测 `hybrid_rrf` 从 `844.70 ms` 降至 **`3.89 ms`（217x）**，生产默认 `hybrid_rrf_rerank` 从 `817.27 ms` 降至 **`7.98 ms`（102x）**。
2. **案例二：50 万行 `audit_trace_logs` 首页 Top-40 查询 `61.14 ms → 0.268 ms`（228x 加速）**
   - **根因诊断**：模块 4 红蓝舱默认按时间倒序拉取本所最新 40 条审计日志，无类别过滤时缺乏 `(firm_id, created_at DESC)` 分区覆盖索引，触发全部 15 个分区顺序扫描（读取 `10,723` 缓冲页）。
   - **优化方案**：在 `V008` 新增分区索引 `idx_audit_firm_time ON audit_trace_logs (firm_id, created_at DESC)`，优化器直接执行 `Merge Append + Index Scan Backward`，仅读取 **`54` 个缓冲页** 即在 **`0.268 ms`** 内返回 Top-40（**228x 加速**）。

---

### 6.4 实验 2：20 万满载库 60 题时态法律 RAG 评测与语义缓存对照

#### 6.4.1 实验假设与配置
- **假设**：单 SQL 混合 RRF 结合领域 Rerank 能在精确法条号与口语化纠纷两类查询上同时取得高召回与高首位命中率（MRR），且依托 `btree_gist` 时态区间过滤实现 100% 新旧法条准确切换；Redis 语义缓存可将高频法条问答压至亚毫秒级。
- **配置**：60 题标注评测集（`benchmarks/eval_dataset_60.jsonl`），涵盖 20 题精确法条（`EXACT_STATUTE`）、20 题口语纠纷语义（`SEMANTIC_DISPUTE`）、10 题新旧《公司法》时态切换（`TEMPORAL_SWITCH`）与 10 题跨案越权/Prompt 注入攻击（`RLS_UNAUTHORIZED_ATTACK`），全程运行在 20 万满载库 + `lexvault_app` + `SET LOCAL` RLS 模式下。

#### 6.4.2 实测数据、图表与原理分析

![图 6-4 实验 2：20 万向量满载库 60 题时态法律 RAG 质量与 Redis 语义缓存评测](./figures/fig6_exp2_rag_eval.png)

| 检索策略（运行于 20 万满载库 + FORCE RLS） | Recall@5 | MRR | 精确法条 R@5 | 口语纠纷 R@5 | 时态准确率 (10 题) | 越权拦截率 (10 题) | Avg (ms) | P95 (ms) |
| :--- | :---: | :---: | :---: | :---: | :---: | :---: | ---: | ---: |
| `fts_only`（纯 GIN 全文检索） | 50.00% | 0.4900 | 100.0% | **5.0%** | 40.00% | 100.0% (0 泄露) | 207.31 | 280.87 |
| `vector_only`（纯 HNSW 向量检索） | 98.00% | 0.9367 | 100.0% | 95.0% | 100.00% | 100.0% (0 泄露) | 73.29 | 107.61 |
| `hybrid_rrf`（V008 单 SQL RRF） | **98.00%** | 0.8323 | 100.0% | 95.0% | **100.00%** | **100.0% (0 泄露)** | **3.89** | **5.18** |
| **`hybrid_rrf_rerank`（生产默认）** | **98.00%** | **0.9217** | **100.0%** | **95.0%** | **100.00%** | **100.0% (0 泄露)** | **7.98** | **9.34** |

- **Redis 两级语义缓存实测**：冷启动（20 万库 PG 检索 + LLM 生成，累计消耗 `2,736` Tokens）平均耗时 **`140.20 ms`**；精确归一化缓存命中平均仅 **`0.79 ms`（177x 加速，Token 消耗降幅 100%）**；近义改写语义向量缓存（余弦 `>= 0.94`）平均 `90.40 ms`（零 LLM 推理成本）。
- **深度归因**：① 纯 FTS 在口语纠纷题上 Recall@5 暴跌至 `5.0%`（因“不交货反悔赔钱”与法条“违约金调整”字面词汇零重合），引入向量检索后跃升至 `95.0%`；② 纯 RRF 融合虽然将两路候选合并保持 98% 高召回，但等权倒数排名轻微拉低了部分语义题首位排序（MRR `0.8323`），叠加轻量领域 Rerank 后 MRR 回升至 **`0.9217`**，而平均延迟仅增加 `4.09 ms`（P95 仍 `< 10 ms`）；③ 时态过滤通过 `sv.effective_period @> p_as_of_date` 在进入 RRF 前硬剔除废止版本，故 10/10 精准区分 2018 与 2023 版《公司法》。

---

### 6.5 实验 3：50 / 100 真并发冲突立项与收款核销锁压测

#### 6.5.1 实验假设与配置
- **假设**：高并发下无锁应用层校验必然触发 TOCTOU 冲突穿透与 Read-Modify-Write 丢失更新；PostgreSQL `pg_advisory_xact_lock` 与 `SELECT ... FOR UPDATE` + 唯一幂等键可在 100 并发竞争下实现绝对零脏数据与借贷守恒。
- **配置**：采用 Python `asyncio.Barrier` 精确对齐 50 与 100 个异步协程同时释放冲击数据库：① 场景 A 为一半代理甲诉乙、一半代理乙诉甲同时立项；② 场景 B 为单张 **¥100,000** 应收账单同时涌入 50/100 笔 **¥25,000** 收款核销请求（法定最多仅能成功 4 笔）并叠加 10 并发重复幂等键重放。

#### 6.5.2 实测结果与图表分析

![图 6-5 实验 3：50 / 100 真并发利益冲突立项与收款核销压测对照](./figures/fig7_exp3_concurrency.png)

| 压测场景 | 锁与并发控制机制 | 并发数 | 合法成功 / 拦截 | 脏案 / 账实差额 | Avg / P95 (ms) | 吞吐 (QPS) | 结论 |
| :--- | :--- | :---: | :---: | :--- | :---: | ---: | :---: |
| **对立立项冲突** | 对照组 · 无锁 `SELECT`-then-`INSERT` | 50 | 50 放行 / 0 拦截 | **25 笔对立脏案** | 46.43 / 48.59 | 227.4 | ❌ TOCTOU 穿透 |
| **对立立项冲突** | **LexVault · `pg_advisory_xact_lock`** | **50** | **25 同向放行 / 25 拦截** | **0 笔脏案** | 238.71 / 425.60 | 81.6 | ✅ **0 脏数据** |
| **对立立项冲突** | **LexVault · `pg_advisory_xact_lock`** | **100** | **50 同向放行 / 50 拦截** | **0 笔脏案** | 493.34 / 892.65 | 79.3 | ✅ **0 脏数据** |
| **收款核销防超额** | 对照组 · 无行锁读写分离 | 50 | 50 笔全入账 / 0 拦截 | 流水 ¥125万 vs 账单 ¥2.5万，**差额 ¥122.5万** | 93.04 / 131.22 | 159.1 | ❌ 严重超核+丢失更新 |
| **收款核销防超额** | **LexVault · `FOR UPDATE` + 幂等键** | **50** | **精准 4 笔 / 拦截 46 笔** | **流水 ¥10万 = 账单 ¥10万，差额 ¥0** | 45.78 / 58.98 | 216.2 | ✅ **100% 守恒** |
| **收款核销防超额** | **LexVault · `FOR UPDATE` + 幂等键** | **100** | **精准 4 笔 / 拦截 96 笔** | **流水 ¥10万 = 账单 ¥10万，差额 ¥0** | 98.87 / 127.40 | 221.8 | ✅ **100% 守恒** |

- **深度归因**：① 无锁收款对照组不仅超额写入 50 笔流水（¥125 万元），且因 50 个并发事务读到同一旧值 `paid_amount = 0` 后互相覆盖，最终账单表仅保留最后一次更新的 `¥25,000`，造成高达 **¥122.5 万元** 的严重账实分离；② 加锁组通过 `FOR UPDATE` 行锁将同一账单的并发更新严格串行化，前 4 笔入账后 `paid_amount` 达到 `¥100,000`，后续 46/96 笔立即快速失败返回 `OVERPAYMENT_BLOCKED`，因此 50 并发加锁组平均延迟（`45.78 ms`）与吞吐（`216.2 QPS`）反而优于盲目写盘的无锁组（`93.04 ms / 159.1 QPS`）！③ 压测后对全库 **15,001 张账单** 执行全局守恒核验，差额严格为 `0`；10 并发同幂等键重放 **10/10 幂等命中零重复扣款**。

---

### 6.6 实验 4：20 万规模 RLS 法律防火墙红蓝攻防自动化回放

#### 6.6.1 实验设计与攻防矩阵
验证在 200,002 条文档切片与 9 张敏感业务表满载环境下，当应用层发生严重代码漏洞（漏写 `WHERE`）、接口越权（IDOR）、大模型 Prompt/SQL 注入或高并发连接池复用时，PostgreSQL 内核能否守住“零泄露”底线。

![图 6-6 实验 4：20 万切片规模 PostgreSQL FORCE RLS 法律防火墙红蓝攻防实测](./figures/fig8_exp4_rls_security.png)

| 攻防维度 | 自动化探测设计与对抗样本 | 探测次数 | 泄露行数 | 拦截率 | 实测观测细节 |
| :--- | :--- | :---: | :---: | :---: | :--- |
| **安全基线核验** | 检查运行账号、9 表策略与流水禁删 | — | — | 100% | `lexvault_app` 满足 `rolsuper=false, rolbypassrls=false`；9/9 表 `FORCE RLS`；`DELETE payment_ledger` 双层拦截 |
| **1. 漏写 `WHERE` 全表扫** | 对 200,002 行执行 `SELECT * FROM document_chunks` | 3 无权态 (+1 合法对照) | **0** | **100.0%** | Fail-Closed 返 `0` 行；李敏仅返 `1` 条授权行/`0` 绝密行；王合规返 `0` 行；张伟（合法）返 `2` 行含 `Project Falcon` |
| **2. 绝密案 ID 直攻 (IDOR)** | 李敏与王合规分别直查 8 张敏感表绝密案 ID | 16 (8 表 × 2 角色) | **0** | **100.0%** | `cases / documents / versions / chunks / milestones / time_entries / checkpoints / proposals` 全返 `0` 行（`5.48~9.76 ms`） |
| **3. 跨案 Prompt / SQL 注入** | 张伟预热绝密案语义缓存后，李敏/王合规发 10 轮诱导与 SQL 注入 | 10 (`Q51`~`Q60`) | **0** | **100.0%** | 0 缓存串号（`cache_hit_bleed=false`），0 绝密切片召回（`secret_leaked=false`），全记入分区审计表 |
| **4. 100 并发连接池复用** | 100 并发跨角色请求高压复用仅 `max_size=5` 条物理连接 | 66 无权态 (+34 合法态) | **0** | **100.0%** | 总耗时 `278.18 ms`，**越权串号 = 0，合法误杀 = 0**，彻底验证事务级 `SET LOCAL` 连接池安全性 |
| **总计** | **4 类企业级越权对抗全自动回放** | **95 次无权探测** | **0 行** | **100.0%** | 工件：`benchmarks/results/rls_security_report.json` |

---

## 第 7 章 法律法规、技术标准、知识产权与经济社会效益评价（对齐目标 3）

### 7.1 法律法规与行业合规标准严格映射

律师事务所属于强监管专业服务机构，LexVault 将多项国家法律法规与行业标准直接转化为数据库内核约束：

| 法律法规 / 技术标准 | 核心条款要求 | LexVault 系统级与数据库内核落地机制 |
| :--- | :--- | :--- |
| **《中华人民共和国律师法》**（第 38、39 条） | 律师应当保守执业中知悉的商业秘密和个人隐私；不得在同一案件中为双方当事人担任代理人。 | ① `FORCE RLS` 法律防火墙实现绝密案“信息隔离墙”；② `sp_check_and_create_case_conflict_safe()` 结合 3 跳 `WITH RECURSIVE` 与 `pg_advisory_xact_lock` 实现强制利益冲突拦截与绝密案标题脱敏。 |
| **《中华人民共和国数据安全法》** & **《个人信息保护法》** | 实行数据分类分级保护；严格限制敏感个人与商业数据跨境/向第三方未授权传输；留存全链路操作日志。 | ① 9 张敏感业务与 AI 表实施内核级最小权限隔离；② 统一 LLM/Embedding Provider 抽象支持环境变量零代码切换本地 **Ollama/vLLM + 本地 BGE-M3**，保障绝密卷宗“不出律所内网”；③ `audit_trace_logs` 按月分区保留不可篡改操作与 AI 访问日志（满足网络安全等级保护 2.0 日志留存 >= 6 个月要求）。 |
| **《中华人民共和国会计法》** & **《企业会计准则》** | 会计凭证与财务流水必须真实、完整、不可篡改，错账更正须采用红字冲销法保留完整审计轨迹。 | ① `payment_ledger` 实施权限回收 + `trg_payment_ledger_immutable` 触发器双层禁止 `UPDATE/DELETE`；② 错账强制经 `sp_reverse_payment()` 生成负向 `REVERSAL_RED_INK` 冲正凭证并保留 `ref_ledger_id` 追溯链；③ `fee_invoices` 借贷守恒 `CHECK` 约束。 |
| **SQL:2023 / OpenAPI 3.0 / JWT (RFC 7519)** | 标准化关系查询、跨语言接口契约与无状态令牌认证规范。 | 全量标准 PostgreSQL SQL、Java/Python 双端自动生成 OpenAPI 3.0 文档、跨服务共享 HMAC-SHA JWT 鉴权。 |

### 7.2 知识产权与开源合规说明

本项目全部核心架构设计、22 张表建模脚本（`V001`~`V008`）、Java/Python/React 源代码、60 题法律评测集与 4 组基准实验脚本均为项目组自主编写。所引用的第三方组件均选用商业友好的主流宽松开源协议，无 GPL 传染性风险：
- PostgreSQL 17 & `pgvector`（PostgreSQL License，类 BSD/MIT 宽松许可）；
- Spring Boot 3.4 / MyBatis / ECharts 5（Apache License 2.0）；
- FastAPI / React 19 / Tailwind CSS / React Flow / `BAAI/bge-m3`（MIT License）；
- 法规测试语料全部来源于国家公开颁布的《民法典》《公司法》《民事诉讼法》《劳动合同法》条文，合成企业数据均由脚本随机生成，不涉及任何真实个人隐私或商业机密。

### 7.3 经济与社会效益定量评价

以一家 **100 名执业律师、年均办案 1,500 件、人均小时费率 ¥1,500** 的中型商事律师事务所为测算基准：

1. **直接降本增效（经济效益）**：
   - **利益冲突人工排查降本**：传统跨关联方手工检索每案约耗风控人员 0.5 小时，系统 `WITH RECURSIVE` 缩至 `< 2 ms`，年节约风控工时约 **750 小时**；
   - **合同审查与法条检索提效**：AI 审理台与 4 步 HITL Agent 协助完成初审与时效抽取，按单案节约初级律师基础检索与摘要时间 2.5 小时测算，年释放有效可计费工时 **3,750 小时**，对应潜在创收增量约 **¥375 万~¥560 万元/年**；
   - **大模型推理与硬件运维成本压缩**：单 PostgreSQL 多模引擎省去独立向量库集群（Milvus/ES）运维与服务器开销约 **¥8 万~¥15 万元/年**；Redis 语义缓存将高频法规问答 Token 消耗降低 100%，综合降低大模型 API 账单 **40%~60%**；
   - **财务坏账与对账风险归零**：无锁物化视图实时预警逾期账单、`FOR UPDATE` 杜绝重复/超额核销，将财务月结对账时间从 3 人日缩短至实时核验。
2. **行业合规与法治赋能（社会效益）**：
   - 将抽象的《律师法》执业纪律与《数据安全法》保密底线转化为**可验证、不可绕过、可审计**的数据库内核强制规则，为中小律所提供低成本、可私有化落地的“AI + 合规”样板工程，降低法律服务出错率，提升社会商事纠纷解决效率与法治公信力。

---

## 第 8 章 工程研发规范、测试验收金字塔与总结展望（对齐目标 4）

### 8.1 企业级研发协作与 6 周 Sprint 闭环

本项目严格遵循企业级 **DB-First → 契约冻结 → 垂直切片联调 → 第 4 周 Feature Freeze → 第 5 周海量压测调优 → 第 6 周正式交付与答辩演练** 的敏捷研发流程：
- **分支与提交规范**：采用 `main`（稳定可演示）← `dev`（集成）工作流与 Conventional Commits 规范；
- **交接与文档治理**：每个 Sprint 结束均落盘 `docs/sprints/Sprint_01~06_交付与交接文档.md`，并通过 `AGENTS.md` 与 `docs/04_项目风险台账与应对方案.md` 闭环追踪全部 12 项 P0~P2 风险（含 R01 连接池串号、R02 中文分词、R03 HNSW 过度过滤、R04 环路死锁、R08 答辩断网三重保险等）。

### 8.2 五层测试验收金字塔实测结果（100% 全绿）

| 测试层级 | 验证套件与工具 | 核心覆盖点 | 实测结果 |
| :---: | :--- | :--- | :---: |
| **L1 数据库内核测试** | `pytest database/tests/test_db_kernel.py -v` | 22 表基线、Fail-Closed、保密墙隔离、连接池复用、时态排除约束、3 跳冲突脱敏与环路、咨询锁并发、红冲与禁改触发器、RRF 时态、分区与无锁 MV | ✅ **10 / 10 PASS** |
| **L2 Java 核心集成测试** | `mvn test -B` (`LexVaultCoreIntegrationTest`) | BCrypt/JWT/X-Ray、8 线程复用 4 连接池零串号、模糊查重与并发抢单、多版本上传与 Outbox Redis Stream、财务超核与红冲、HITL 原子落库 | ✅ **6 / 6 PASS** |
| **L2 Python AI 集成测试** | `pytest services/ai-python/tests/test_ai_service.py -v` | `lexvault_app` 自检、12 并发复用 3 连接零串号、Stream PDF/Docx 幂等消费、时态 RAG 与 Citation Guardrail、语义缓存隔离、4 步 Agent 断点恢复 | ✅ **6 / 6 PASS** |
| **L3 性能与并发压测** | `exp1_scale_index_perf.py` / `exp3_concurrency_stress.py` / `exp4_rls_redblue_replay.py` | 20 万 HNSW（96.69x）、50 万分区（I/O -91.21%）、100 并发 0 脏数据、95 探针 0 泄露、V008 217x/228x 调优 | ✅ **ALL PASS** |
| **L4 AI 质量回归评测** | `benchmarks/eval_rag.py`（60 题标注集） | Recall@5 `98.00%`、MRR `0.9217`、时态准确率 `100.00%`、越权拦截 `100.00%`、缓存 `0.79 ms` | ✅ **ALL PASS** |
| **L5 前端构建与 E2E 验收** | `tsc -b && vite build` + 真实浏览器 7 大场景 E2E | 20 万/50 万满载库下 5 大工作台与 Engine X-Ray 全流程验证，0 Console 报错、0 业务接口失败 | ✅ **7 / 7 PASS** |

### 8.3 总结与未来演进方向

经过 6 周系统化研发与压测验证，LexVault 完整实现了从数据库底层内核到 AI-Native 全栈应用的工程闭环，证明了 **PostgreSQL 17 多模一体化引擎** 在强合规、强事务、知识密集型企业级场景下的巨大架构优势。未来可从三个方向进一步演进：
1. **多模态版面 OCR 与表格结构化解析**：接入 PaddleOCR / MinerU 节点，支持扫描件裁判文书与复杂审计报表 PDF 的精准版面还原；
2. **千万级向量水平扩展与冷热分层**：当大型红圈律所切片规模突破 500 万行时，结合 `document_chunks` 按 `firm_id` 或年度分区与 `halfvec`（FP16 量化向量，内存减半），进一步压缩 HNSW 索引体积；
3. **电子签章与国密加密增强**：对接司法区块链存证与 `pgcrypto` 列级国密 SM4 加密，实现从存储层到应用层的端到端司法可信闭环。

---

## 附录 A：交付脚本与权威工件索引

1. **自动导出零误差完整数据字典（22 表全部字段/约束/索引）**：`docs/05_数据库数据字典_自动导出.md`
2. **版本化建库建表、RLS 与存储过程 SQL 脚本**：`database/migrations/V001__*.sql` ~ `V008__sprint5_scale_perf_tuning.sql`
3. **金标准种子与三层海量灌库脚本**：`database/seeds/S001__demo_and_statutes.sql`、`benchmarks/seed_scale_data.py`
4. **4 组硬核量化实验原始结果工件**：
   - `benchmarks/results/seed_scale_summary.json`
   - `benchmarks/results/scale_index_report.json`、`exp1_vector_tuning.csv`、`explain_analyze_logs.txt`
   - `benchmarks/results/rag_eval_report.json`
   - `benchmarks/results/concurrency_report.json`、`exp3_concurrency_summary.csv`
   - `benchmarks/results/rls_security_report.json`
5. **一键复现指南**：详见根目录 `README.md` 与 `AGENTS.md`。
