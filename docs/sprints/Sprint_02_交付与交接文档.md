# LexVault Sprint 2 交付与交接文档（Java 核心业务服务与安全底座）

> **交接日期**：2026-12-08  
> **Git 分支与基线**：`main`（Sprint 1 基线 `463bebf`）← `dev`（Sprint 2 完整交付）  
> **Sprint 目标**：基于 Spring Boot 3.4 + MyBatis 原生 SQL + JDK 21 交付律所全部强事务、强合规核心业务 API，打通连接池安全事务级 `SET LOCAL` RLS 注入、利益冲突并发锁、多版本文书上传 + Outbox Redis Stream 投递、不可变红冲账务、无锁物化视图看板与 HITL AI 提案审批落库。  
> **验收结论**：✅ **ALL PASS（L2 服务集成测试 6 / 6 连续两轮 100% 通过 + L1 数据库内核测试 10 / 10 回归通过 + Spring Boot Fat JAR 离线打包成功）**，可无缝移交后续开展 **Sprint 3（Python FastAPI AI 引擎与异步向量管线）**。

---

## 一、实测运行环境与关键基线变更

| 组件 / 工具 | 实测版本 / 配置 | 状态 |
| :--- | :--- | :---: |
| **Java / Maven** | OpenJDK `21.0.13.1` + Apache Maven `3.8.7`（WSL Ubuntu） | ✅ 已验证 |
| **核心框架** | Spring Boot `3.4.3` + MyBatis Spring Boot Starter `3.0.4` + JJWT `0.12.6` + Springdoc OpenAPI `2.8.5` | ✅ 已验证 |
| **PostgreSQL 连接账号** | **严格单连 `lexvault_app`**（无 `SUPERUSER`、无 `BYPASSRLS`） | ✅ 恪守红线 |
| **Redis 宿主机端口** | `127.0.0.1:16379 -> 6379`（已调整避开 WSL 本机 `redis-server` 6379 占用，密码 `lexvault_redis_dev_pwd`） | ✅ Healthy (`PONG`) |
| **本地文书共享存储** | 项目根 `storage/`（支持 `LEXVAULT_STORAGE_DIR` 覆盖，已入 `.gitignore`，URI 协议 `local://cases/...`） | ✅ 已落盘验证 |
| **演示账号登录密码** | `S001` 已升级为真实 BCrypt (`$2a$10$`) 哈希，统一开发密码 **`LexVault@2026`** | ✅ 已验证 |

---

## 二、Sprint 2 交付物清单（文件级交接索引）

### 2.1 数据库辅助与工程配置更新
- `database/seeds/S001__demo_and_statutes.sql`：3 名金标准演示律师升级为真实 BCrypt 哈希（开发密码 `LexVault@2026`）。
- `database/scripts/refresh_kpi_mv.py`：独立运维脚本，使用 `lexvault_migrator` + `autocommit=True` 执行无锁 `REFRESH MATERIALIZED VIEW CONCURRENTLY mv_firm_kpi_summary`。
- `infra/docker-compose.yml` / `.env.example`：Redis 宿主机映射端口默认改为 `16379:6379`，补充 `LEXVAULT_STORAGE_DIR` 与 `LEXVAULT_DEMO_AUTH_ENABLED`。

### 2.2 `services/core-java` 核心模块架构（58 个主源文件 + 集成测试套件）

| WBS | 核心包路径 | 关键实现与架构亮点 |
| :--- | :--- | :--- |
| **W2.1** | `config/`、`security/`、`xray/`、`common/`、`auth/` | ① **`RlsDataSourceTransactionManager`** 重写 `doBegin()`，在每次 `@Transactional` 物理连接事务起点原子执行 `set_config('app.current_*', ?, true)`（`SET LOCAL`），杜绝 HikariCP 连接复用串号与 AOP 自调用绕过；② **`JwtAuthenticationFilter`** + BCrypt 登录 + `demo-switch` 快捷切号；③ **`EngineTraceResponseAdvice`** 自动在所有响应写入 Base64 UTF-8 JSON `X-Engine-Trace` 响应头（并已配置 CORS Exposed Header）；④ **`GlobalExceptionHandler`** 精确映射 PostgreSQL `P0001`/`P0002`/`23505`/`42501`/`23P01` 错误码。 |
| **W2.2** | `client/`、`conflict/`、`mapper/ClientMapper`、`ConflictMapper` | ① 客户主档 `pg_trgm` 模糊查重（`idx_clients_firm_name_trgm`）与关联方图谱 CRUD；② 调用 `sp_check_and_create_case_conflict_safe(...)` 实现 3 跳 `WITH RECURSIVE` 冲突拦截 + 绝密案标题脱敏；③ **`POST /api/v1/conflicts/concurrent-demo`** 双线程 `CyclicBarrier` 并发抢单实测端点。 |
| **W2.3** | `cases/`、`document/`、`security/RlsProbe*` | ① 案件列表/状态、保密墙 `case_members` 授权管理、诉讼节点管理（全走 `FORCE RLS`）；② 多版本文书上传：同事务算 64 位 SHA-256、失效旧版切片（`is_latest_version=false`）、落盘 `local://` 文件并写 `outbox_events`；③ **`OutboxRelayService`**（`FOR UPDATE SKIP LOCKED` + 提交后即时推送 + `@Scheduled` 兜底轮询）投递 Redis Stream `lexvault:doc_events`；④ **`POST /api/v1/security/rls-probe`** 红蓝攻防后端探针（无 `WHERE` 全表探测 + 绝密案直攻探测 + 写 `audit_trace_logs` 分区告警）。 |
| **W2.4** | `finance/`、`proposal/`、`mapper/FinanceMapper`、`ProposalMapper` | ① 工时填报自动快照 `lawyers.hourly_rate` 至 `rate_snapshot`、审批与关联开票（批量标记 `BILLED`）；② 调用 `sp_allocate_payment()`（幂等 + `FOR UPDATE` 防超核）与 `sp_reverse_payment()`（不可变红冲 + 防二次冲正）；③ 严格以 `lexvault_app` 只读查询无锁物化视图 `mv_firm_kpi_summary`；④ **HITL 提案审批引擎**（`FOR UPDATE` 幂等锁 + 原子落库 `case_milestones` / `time_entries` 并保留 `source_proposal_id` + 分区审计）。 |

---

## 三、全量 REST API 契约总览（OpenAPI 3.0：`/swagger-ui.html`）

| 域 | 方法与路径 | 核心能力 / 调用数据库对象 |
| :--- | :--- | :--- |
| **认证** | `POST /api/v1/auth/login` | 邮箱 + BCrypt 校验签发 JWT |
| **认证** | `POST /api/v1/auth/demo-switch` / `GET /api/v1/auth/demo-accounts` / `GET /api/v1/auth/me` | 受 `LEXVAULT_DEMO_AUTH_ENABLED` 控制的答辩一键切角与当前身份查询 |
| **客户与图谱** | `GET /api/v1/clients?q=...` / `POST /api/v1/clients` | `pg_trgm` 模糊查重与归一化客户注册 |
| **客户与图谱** | `GET/POST/DELETE /api/v1/clients/relations` | 股权与关联方图边维护（供 React Flow 渲染） |
| **利益冲突** | `POST /api/v1/conflicts/intake` / `GET /api/v1/conflicts/checks` | 调用 `sp_check_and_create_case_conflict_safe` 并写 `CONFLICT_CHECK` 分区审计 |
| **利益冲突** | `POST /api/v1/conflicts/concurrent-demo` | 双线程 `CyclicBarrier` 并发对立立项演练（稳态 `1 CLEAR + 1 CONFLICT_BLOCKED`） |
| **案件与授权** | `GET /api/v1/cases` / `GET /api/v1/cases/{caseId}` / `PATCH .../status` | 严格受 `FORCE RLS` 隔离的案件视图 |
| **案件与授权** | `GET/POST/DELETE /api/v1/cases/{caseId}/members` | `case_members` 保密墙成员授权矩阵管理 |
| **诉讼节点** | `GET/POST/PATCH /api/v1/cases/{caseId}/milestones` | 诉讼节点与法定时效管理（含 `source_proposal_id` 溯源） |
| **文书与 Outbox** | `GET /api/v1/cases/{caseId}/documents` / `GET .../{docId}/chunks` | 卷宗版本元数据与最新结构化切片查询（供前端溯源高亮） |
| **文书与 Outbox** | `POST /api/v1/cases/{caseId}/documents/upload` | Multipart 上传（同事务 SHA-256 + 旧版失效 + Outbox → Redis Stream） |
| **文书与 Outbox** | `GET /api/v1/outbox/events` / `POST /api/v1/outbox/relay-now` | 查看发件箱状态与手动触发 Relay |
| **红蓝安全舱** | `POST /api/v1/security/rls-probe` / `GET /api/v1/security/audit-logs` | 无 `WHERE` 全表扫 / 绝密案直攻探测 + 分区 `audit_trace_logs` 查询 |
| **财务与 KPI** | `GET/POST /api/v1/finance/time-entries` / `POST .../{entryId}/approve` | 工时记录（费率快照）与审批 |
| **财务与 KPI** | `GET/POST /api/v1/finance/agreements` / `GET/POST /api/v1/finance/invoices` | 收费协议与应收账单开票 |
| **财务与 KPI** | `GET /api/v1/finance/ledger` / `POST .../payments/allocate` / `POST .../payments/{ledgerId}/reverse` | 不可变流水查询、调用 `sp_allocate_payment` & `sp_reverse_payment` |
| **财务与 KPI** | `GET /api/v1/finance/kpi-summary` | 只读查询无锁物化视图 `mv_firm_kpi_summary` + 本所实时汇总 |
| **HITL 审批** | `GET /api/v1/proposals` / `POST /api/v1/proposals/{id}/approve` / `POST .../reject` | 审批 `ADD_MILESTONE` / `DRAFT_TIME_ENTRY` / `CONTRACT_RISK_FLAG` 原子落库 |

---

## 四、自动化验收测试结果（实测证据）

### 4.1 实测命令与连续回归结果
```bash
# 重置并灌入 BCrypt 金标准种子
python3 database/scripts/migrate.py --reset --seed
# 连续两轮 L2 SpringBootTest 端到端集成验收（连接池刻意压至 max=4 验证多线程复用）
cd services/core-java && mvn test -B -o && mvn test -B -o
# L1 数据库内核 10 项验收测试 + 无锁物化视图刷新
python3 database/scripts/refresh_kpi_mv.py
pytest database/tests/test_db_kernel.py -v
```
- **L2 集成测试（`LexVaultCoreIntegrationTest`）**：
  - 第 1 轮：**Tests run: 6, Failures: 0, Errors: 0, Skipped: 0 (6.179 s)**
  - 第 2 轮：**Tests run: 6, Failures: 0, Errors: 0, Skipped: 0 (5.165 s)**
- **L1 数据库内核测试（`test_db_kernel.py`）**：**10 passed**（100% 回归无破坏）

### 4.2 L2 集成测试用例明细表

| 用例 | 测试方法 | 验证的核心机制 | 实测结果 |
| :---: | :--- | :--- | :---: |
| **J01** | `test01_AuthLoginDemoSwitchAndEngineXRayHeader` | BCrypt 登录校验、错误密码 401、Demo 切角签发 JWT、`X-Engine-Trace` Base64 JSON 响应头 | ✅ PASS |
| **J02** | `test02_MultiThreadedHikariPoolRlsZeroCrossLeakage` | **8 线程 24 并发请求共用 4 个 HikariCP 物理连接**交替执行张伟/李敏/王合规探测，验证 `SET LOCAL` 0% 串号与分区审计告警落库 | ✅ PASS |
| **J03** | `test03_ClientsFuzzySearchConflictRedactionAndConcurrentIntakeRace` | `pg_trgm` 模糊查重、二层股权穿透拦截、绝密案标题脱敏（零 `Falcon` 泄露）、双线程并发抢单精准 `1 CLEAR + 1 CONFLICT_BLOCKED` | ✅ PASS |
| **J04** | `test04_DocumentMultiVersionUploadOldChunkInvalidationAndOutboxRedisStream` | 越权上传拦截、v1 上传算 64 位 SHA-256 并实时落入 Redis Stream `lexvault:doc_events`、v2 升级原子失效旧版切片（`is_latest_version=false`） | ✅ PASS |
| **J05** | `test05_FinanceTimeEntriesOverpaymentIdempotencyRedInkAndKpiMv` | 工时费率快照与关联开票、`sp_allocate_payment` 幂等重放、超额核销 409 `OVERPAYMENT_BLOCKED`、`sp_reverse_payment` 红冲与防二次冲正、`mv_firm_kpi_summary` 只读查询 | ✅ PASS |
| **J06** | `test06_HitlProposalApprovalAtomicCommitAndRlsIsolation` | 李敏越权审批绝密案提案 404、`ADD_MILESTONE` / `DRAFT_TIME_ENTRY` / `CONTRACT_RISK_FLAG` 原子落库并保留 `source_proposal_id`、重复审批 409 幂等防护 | ✅ PASS |

---

## 五、Sprint 3（Python FastAPI AI 引擎）接手冻结契约

### 5.1 Redis Stream Outbox 消费契约
- **Redis 连接**：`127.0.0.1:16379`，密码 `lexvault_redis_dev_pwd`
- **Stream Key**：`lexvault:doc_events`（建议使用消费组 `XGROUP CREATE lexvault:doc_events lexvault_ingest_group $ MKSTREAM`）
- **消息字段**：`event_id`、`firm_id`、`aggregate_type` (`DOCUMENT_VERSION`)、`aggregate_id` (`version_id`)、`event_type` (`DOC_VERSION_UPLOADED`)、`payload`（JSON 字符串）：
  ```json
  {
    "firm_id": "11111111-1111-1111-1111-111111111111",
    "case_id": "44444444-4444-4444-4444-444444444401",
    "doc_id": "...",
    "version_id": "...",
    "version_no": 1,
    "file_name": "supply_contract_v1.pdf",
    "doc_category": "CONTRACT",
    "sha256_hash": "<64-hex>",
    "uploaded_by": "22222222-2222-2222-2222-222222222201",
    "storage_uri": "local://cases/<case_id>/<version_id>/<file_name>",
    "is_version_upgrade": false
  }
  ```
- **文件定位规则**：将 `storage_uri` 的 `local://` 前缀替换为环境变量 `LEXVAULT_STORAGE_DIR`（默认项目根目录下的 `./storage`）即可直接读取二进制文书。
- **Worker 幂等回写**：消费写入 `document_chunks`（受 `UNIQUE (version_id, page_no, para_index)` 保护，用 `ON CONFLICT DO NOTHING`）后，回写 `document_versions.index_status = 'INDEXED'` 及 `outbox_events.status = 'DONE'`。

### 5.2 HITL `ai_action_proposals.structured_payload` 冻结 Schema
Python Agent 写入 `ai_action_proposals`（`status = 'PENDING'`）时，严格遵守以下 JSON 结构即可被 Java `POST /api/v1/proposals/{id}/approve` 零适配原子落库：
1. **`ADD_MILESTONE`**：`{ "stage_name": "...", "title": "...", "due_date": "YYYY-MM-DD", "priority": "STATUTORY_REDLINE|HIGH|NORMAL" }`
2. **`DRAFT_TIME_ENTRY`**：`{ "work_date": "YYYY-MM-DD", "billable_hours": 1.5, "description": "..." }`
3. **`CONTRACT_RISK_FLAG`**：`{ "severity": "HIGH|MEDIUM", "clause": "...", "summary": "...", "due_date": "YYYY-MM-DD" (可选，若提供则自动同步创建 HIGH 整改节点) }`

### 5.3 JWT 互通约定
Java 签发的 HMAC JWT 使用 `.env` 中的 `JWT_SECRET`（注：Sprint 3 联调实测 JJWT `0.12.6` 在默认 51 字节密钥下自动选用 `HS384`，故 FastAPI 已兼容校验 `HS256`/`HS384`/`HS512`），Claims 包含 `sub` (`lawyer_id`)、`firm_id`、`role`、`full_name`、`email`。Sprint 3 FastAPI 使用同一个 `JWT_SECRET` 校验 Bearer Token 并在 `psycopg3` 事务内执行 `SET LOCAL` 即可与 Java 共享同一套认证体系。
