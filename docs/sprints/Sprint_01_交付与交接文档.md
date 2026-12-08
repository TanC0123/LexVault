# LexVault Sprint 1 交付与交接文档（DB-First 底座与内核验收报告）

> **交接日期**：2026-12-07  
> **Sprint 目标**：完成基础设施即代码（PostgreSQL 17 `pgvector` + Redis 7）、全部 22 张表版本化 DDL、RLS 法律防火墙、核心 PL/pgSQL 存储过程与时态混合检索函数、金标准种子数据及 10 项数据库内核自动化验收测试。  
> **验收结论**：✅ **ALL PASS（10 / 10 自动化测试连续两轮 100% 通过 + Redis Stream 冒烟通过 + 数据字典实时导出完成）**，可无缝移交后续团队开展 **Sprint 2（Java Spring Boot 3 核心业务服务）**。

---

## 一、实测运行环境基线

| 组件 / 工具 | 实测版本 / 配置 | 状态 |
| :--- | :--- | :---: |
| **PostgreSQL** | `PostgreSQL 17.12 (Debian 17.12-1.pgdg12+1)` via `pgvector/pgvector:pg17` | ✅ Healthy (`127.0.0.1:5432`) |
| **核心数据库扩展** | `vector 0.8.7`、`pg_trgm 1.6`、`btree_gist 1.7`、`pgcrypto 1.3` | ✅ 已加载 |
| **向量维度规格** | `vector(1024)`（适配 **`BAAI/bge-m3`**） | ✅ 已统一建表与 HNSW 索引 |
| **Redis** | `redis:7-alpine`（AOF 持久化 + 密码认证 + Stream 可用） | ✅ Healthy (`127.0.0.1:6379`) |
| **测试运行环境** | `Python 3.13.9` + `pytest 8.4.2` + `psycopg 3 (binary)` | ✅ 通过 |

---

## 二、Sprint 1 交付物清单（文件级交接索引）

### 2.1 基础设施与工程规范
- `infra/docker-compose.yml`：一键编排 PostgreSQL 17 (`pgvector`) + Redis 7（采用纯命名卷，无 UNC 跨平台挂载兼容性坑；角色与扩展由 `V001` 通过 `migrate.py` 幂等创建）
- `AGENTS.md` / `.env.example` / `.gitignore` / `README.md`
- **工作区交接提示**：当前目录尚未执行 `git init`，建议 Sprint 2 接手团队先初始化 Git 仓库并建立 `main` / `dev` 基线分支。

### 2.2 版本化数据库迁移脚本（`database/migrations/`）
| 迁移文件 | 覆盖对象与核心设计 |
| :--- | :--- |
| `V001__extensions_and_core_org.sql` | 4 扩展、非特权账号 `lexvault_app`（`NOSUPERUSER NOBYPASSRLS`）；表 1~4（`firms`, `lawyers`, `clients`, `entity_relations`）及 `pg_trgm` 索引 |
| `V002__cases_conflicts_and_milestones.sql` | 表 5~8（`cases`, `case_members`, `conflict_checks`, `case_milestones`） |
| `V003__documents_statutes_and_vectors.sql` | 表 9~13（`documents`, `document_versions`, `document_chunks`, `statutes`, `statute_versions`）；1024 维 HNSW 索引、`jieba` 预分词 `GENERATED` `tsvector` + GIN 索引、**`btree_gist` 时态不重叠排除约束** |
| `V004__finance_ai_outbox_and_partitions.sql` | 表 14~22（`time_entries`, `billing_agreements`, `fee_invoices`, `payment_ledger`, `invoice_allocations`, `outbox_events`, `ai_agent_checkpoints`, `ai_action_proposals`, `audit_trace_logs`）；防二次红冲部分唯一索引、14 个按月分区 + DEFAULT 分区、物化视图 `mv_firm_kpi_summary`（含唯一索引支持 `CONCURRENTLY` 无锁刷新） |
| `V005__rls_chinese_wall_policies.sql` | 9 张敏感业务表启用 `ENABLE + FORCE ROW LEVEL SECURITY`，采用事务级 `SET LOCAL` Fail-Closed 设计 |
| `V006__stored_procedures_and_triggers.sql` | `trg_payment_ledger_immutable` 不可变触发器；`sp_check_and_create_case_conflict_safe`（`SECURITY DEFINER` + 3 跳 `WITH RECURSIVE` + `pg_advisory_xact_lock` + 绝密案标题脱敏）；`sp_allocate_payment`；`sp_reverse_payment`；`hybrid_legal_search`（开启 `hnsw.iterative_scan = strict_order` + 时态过滤 + RRF 融合 + 严格继承 RLS） |
| `V007__grants_and_least_privilege.sql` | 对 `lexvault_app` 精确最小权限授权，显式 `REVOKE UPDATE, DELETE` 保护 `payment_ledger` 与 `audit_trace_logs` |

### 2.3 种子数据、工具脚本与自动导出文档
- `database/seeds/S001__demo_and_statutes.sql`：确定性 UUID 演示数据（详见第四节交接账号与靶子数据）
- `database/scripts/migrate.py`：跨 Windows/WSL/Linux 纯 Python TCP 迁移与重置工具
- `database/scripts/export_data_dictionary.py`：从 PG 17 系统目录实时导出零误差数据字典
- `docs/05_数据库数据字典_自动导出.md`：已导出的全部 **22 张表完整数据字典**（可直接用于课程设计说明书）
- `database/tests/test_db_kernel.py`：10 项数据库内核深度自动化测试套件

---

## 三、自动化验收测试结果（实测证据）

### 3.1 迁移与幂等性验证
执行命令：
```bash
python3 database/scripts/migrate.py --reset --seed
pytest database/tests/test_db_kernel.py -v
pytest database/tests/test_db_kernel.py -v
```
- **迁移执行结果**：`V001`~`V007` + `S001` 全部零错误执行成功。
- **连续两轮回归结果**：**10 passed in 0.68s**（第 1 轮）、**10 passed in 0.74s**（第 2 轮），证明测试集与种子数据 100% 幂等可重复运行。

### 3.2 10 项核心测试用例明细表

| 用例编号 | 测试用例名称 | 验证的硬核数据库机制 | 实测结果 |
| :---: | :--- | :--- | :---: |
| **T01** | `test_01_schema_22_tables_extensions_and_role` | 22 张父表完整、4 大扩展就绪、`lexvault_app` 无 `SUPERUSER`/`BYPASSRLS` | ✅ PASS |
| **T02** | `test_02_rls_fail_closed_without_session_context` | 不设 `SET LOCAL` 时 `cases`/`document_chunks` 严格返回 0 行（Fail-Closed） | ✅ PASS |
| **T03** | `test_03_rls_chinese_wall_isolation` | 张伟可见绝密案 `3.85亿元`；李敏裸查全表零泄露；风控官仅见公开案、绝密案零返回 | ✅ PASS |
| **T04** | `test_04_rls_connection_pool_reuse_zero_leakage` | 复用同一物理连接跨 3 个事务交替切换上下文，验证 `SET LOCAL` 零串号 | ✅ PASS |
| **T05** | `test_05_temporal_statute_exclusion_constraint` | 插入重叠生效区间《公司法》第 47 条被 `btree_gist` 抛出 `ExclusionViolation (23P01)` | ✅ PASS |
| **T06** | `test_06_recursive_conflict_multihop_redaction_and_cycle` | 二层控股冲突精准拦截；绝密案冲突返回 `[绝密案件-按保密墙脱敏]`；循环持股图安全终止 | ✅ PASS |
| **T07** | `test_07_concurrent_opposite_side_intake_advisory_lock` | 双线程 Barrier 同步并发对立立项，咨询锁保障精确 1 笔 `CLEAR` + 1 笔 `CONFLICT_BLOCKED` | ✅ PASS |
| **T08** | `test_08_payment_concurrency_idempotency_immutability_and_red_ink` | 并发超额核销精确拦截 1 笔；幂等重放不重复扣款；权限+触发器双层禁止篡改流水；红冲成功且二次红冲被唯一索引拦截 | ✅ PASS |
| **T09** | `test_09_hybrid_legal_search_temporal_and_rls` | `2023-05-01` 仅召回 2018 旧《公司法》，`2025-05-01` 仅召回 2023 新《公司法》；无权律师调用函数查绝密案返回 `[]` | ✅ PASS |
| **T10** | `test_10_partition_routing_pruning_and_concurrent_mv_refresh` | 审计日志精准落入对应月份子分区、`EXPLAIN` 确认分区裁剪、`REFRESH MATERIALIZED VIEW CONCURRENTLY` 成功 | ✅ PASS |

### 3.3 实测过程中发现并修复的问题记录（经验沉淀）
1. **并发测试脚本假死修复**：初版 `test_08` 误将 `f1.result()` 写在 `f2` 提交前导致 `Barrier` 超时，改为双线程并行 submit 后一次通过，精准复现高并发 `OVERPAYMENT_BLOCKED` 竞争。
2. **意外二次验证 `cases` 防物理删除**：`test_06c` 曾试图以 `lexvault_app` 执行 `DELETE FROM cases`，因 `cases` 刻意未开放 `FOR DELETE` RLS 策略被内核静默拦下；测试清理已调整为 `lexvault_migrator` 执行，同时确认了“业务运行时严禁物理删除案件”的合规保护生效。

---

## 四、后续团队接手指南（Sprint 2 启动必读）

### 4.1 固定连接凭证与安全红线
| 账号 | 密码（开发环境） | 允许用途 | 严禁事项 |
| :--- | :--- | :--- | :--- |
| `lexvault_app` | `lexvault_app_dev_pwd` | **Spring Boot 与 FastAPI 唯一运行期账号** | 严禁授予 `SUPERUSER` 或 `BYPASSRLS` |
| `lexvault_migrator` | `lexvault_migrator_dev_pwd` | 仅限执行 DDL 迁移、`REFRESH MATERIALIZED VIEW` 与压测脚本 | **严禁配置进 Java/Python 业务数据源** |
| Redis (`127.0.0.1:6379`，注：Sprint 2 起宿主机端口已改为 **`16379`** 避开 WSL 本机冲突) | `lexvault_redis_dev_pwd` | Stream (`lexvault:doc_events`) + 语义缓存 + 限流 | — |

### 4.2 预置确定性演示 UUID（供 Sprint 2/3/4 直接对齐）
- **律所租户**：`11111111-1111-1111-1111-111111111111`（星辰律师事务所）
- **演示账号**：
  - 张伟（`PARTNER`，公开案 A + 绝密案 B 主承办）：`22222222-2222-2222-2222-222222222201`
  - 李敏（`ASSOCIATE`，仅公开案 A 成员，**绝密案 B 无权**）：`22222222-2222-2222-2222-222222222202`
  - 王合规（`RISK_OFFICER`，可见公开案元数据，绝密案 B 无权）：`22222222-2222-2222-2222-222222222203`
- **演示案件**：
  - 公开案 A（设备采购合同纠纷，违约金 45%）：`44444444-4444-4444-4444-444444444401`
  - 绝密案 B（Project Falcon，含 `3.85 亿元` 靶子切片）：`44444444-4444-4444-4444-444444444402`

### 4.3 Sprint 2（Java Spring Boot 3 团队）接手强制约束
1. **事务级 RLS 注入铁律**：所有访问受保护表的 Service 方法必须标注 `@Transactional`，并在事务入口通过 MyBatis/JDBC 执行：
   ```sql
   SELECT set_config('app.current_firm_id', #{firmId}, true),
          set_config('app.current_lawyer_id', #{lawyerId}, true),
          set_config('app.current_role', #{role}, true);
   ```
   第三个参数 **`true`（等价于 `SET LOCAL`）不可省略**，否则会造成连接池权限泄漏！
2. **Engine X-Ray 透传约定**：关键接口在响应头附带 `X-Engine-Trace`（Base64 或 URL 编码 JSON），包含 `service`、`rls_context`、`sql_or_proc`、`latency_ms` 字段。
3. **Outbox 事件结构约定（对接 Sprint 3 Python Worker）**：上传新文书时在同一事务写 `outbox_events`，`event_type = 'DOC_VERSION_UPLOADED'`，`payload` 必须包含 `firm_id`、`case_id`、`doc_id`、`version_id`、`uploaded_by`、`storage_uri`。
4. **交接验收要求**：Sprint 2 结束时同样需在 `docs/sprints/Sprint_02_交付与交接文档.md` 落地完整交接报告与 JUnit/集成测试结果。
