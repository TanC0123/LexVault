"""
LexVault Sprint 1 — PostgreSQL 17 数据库内核自动化验证套件
测试覆盖项：
  1. Schema 完整性：全部 22 张表、物化视图（MV）、4 个核心扩展与非特权应用角色
  2. 未设置 SET LOCAL 上下文时的 RLS 默认拒绝（Fail-Closed）行为
  3. 主办律师 / 未授权执业律师 / 风控合规官三角色间的 RLS 保密墙（Chinese Wall）隔离
  4. RLS 连接池复用安全性（单物理连接跨事务零上下文泄漏）
  5. 时态法条生效日期区间（daterange）排他约束（btree_gist）
  6. 多跳 WITH RECURSIVE 利益冲突核查、绝密案件标题脱敏与循环持股防死循环保护
  7. 受 pg_advisory_xact_lock 保护的并发双向对立立项拦截
  8. 并发收款核销（FOR UPDATE 行锁）、幂等重放、流水不可变与红冲冲正
  9. 单 SQL `hybrid_legal_search()` 时态法条过滤 + RLS 硬隔离
 10. 按月范围分区（Range Partition）路由/裁剪 + 物化视图 CONCURRENTLY 无锁刷新

运行方式：
  pytest database/tests/test_db_kernel.py -v
"""

from __future__ import annotations

import os
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest

PG_HOST = os.getenv("POSTGRES_HOST", "127.0.0.1")
PG_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
PG_DB = os.getenv("POSTGRES_DB", "lexvault")
MIGRATOR_USER = os.getenv("POSTGRES_MIGRATOR_USER", "lexvault_migrator")
MIGRATOR_PWD = os.getenv("POSTGRES_MIGRATOR_PASSWORD", "lexvault_migrator_dev_pwd")
APP_USER = os.getenv("POSTGRES_APP_USER", "lexvault_app")
APP_PWD = os.getenv("POSTGRES_APP_PASSWORD", "lexvault_app_dev_pwd")

FIRM_ID = "11111111-1111-1111-1111-111111111111"
LAWYER_ZHANG = "22222222-2222-2222-2222-222222222201"  # 合伙人（PARTNER），同时为案件 A 与绝密案件 B 成员
LAWYER_LI = "22222222-2222-2222-2222-222222222202"     # 执业律师（ASSOCIATE），仅为案件 A 成员
LAWYER_WANG = "22222222-2222-2222-2222-222222222203"   # 风控合规官（RISK_OFFICER），非绝密案件 B 成员

ENTITY_XINGHE = "33333333-3333-3333-3333-333333333301"
ENTITY_XINGHE_ROBOT = "33333333-3333-3333-3333-333333333302"
ENTITY_LANJING = "33333333-3333-3333-3333-333333333304"
ENTITY_CYCLE_A = "33333333-3333-3333-3333-333333333306"
ENTITY_CYCLE_B = "33333333-3333-3333-3333-333333333307"
ENTITY_CHENXI = "33333333-3333-3333-3333-333333333308"
ENTITY_DINGSHENG = "33333333-3333-3333-3333-333333333309"

CASE_A = "44444444-4444-4444-4444-444444444401"
CASE_B_SECRET = "44444444-4444-4444-4444-444444444402"
STATUTE_COMPANY = "66666666-6666-6666-6666-666666666601"
INVOICE_DEMO = "88888888-8888-8888-8888-888888888801"


def connect_migrator() -> psycopg.Connection:
    return psycopg.connect(
        host=PG_HOST, port=PG_PORT, dbname=PG_DB, user=MIGRATOR_USER, password=MIGRATOR_PWD
    )


def connect_app() -> psycopg.Connection:
    return psycopg.connect(
        host=PG_HOST, port=PG_PORT, dbname=PG_DB, user=APP_USER, password=APP_PWD
    )


def set_rls_context(cur: psycopg.Cursor, firm_id: str, lawyer_id: str, role: str) -> None:
    cur.execute("SELECT set_config('app.current_firm_id', %s, true)", (firm_id,))
    cur.execute("SELECT set_config('app.current_lawyer_id', %s, true)", (lawyer_id,))
    cur.execute("SELECT set_config('app.current_role', %s, true)", (role,))


def unit_vec_literal(axis: int) -> str:
    arr = ["0"] * 1024
    arr[axis - 1] = "1"
    return "[" + ",".join(arr) + "]"


# ------------------------------------------------------------------------------
# 测试 1：Schema 完整性（22 张表、物化视图、4 个扩展、非特权角色）
# ------------------------------------------------------------------------------
def test_01_schema_22_tables_extensions_and_role():
    expected_tables = {
        "firms", "lawyers", "clients", "entity_relations",
        "cases", "case_members", "conflict_checks", "case_milestones",
        "documents", "document_versions", "document_chunks",
        "statutes", "statute_versions",
        "time_entries", "billing_agreements", "fee_invoices",
        "payment_ledger", "invoice_allocations",
        "outbox_events", "ai_agent_checkpoints", "ai_action_proposals",
        "audit_trace_logs",
    }
    with connect_migrator() as conn, conn.cursor() as cur:
        cur.execute(
            """
            SELECT c.relname
            FROM pg_class c
            JOIN pg_namespace n ON n.oid = c.relnamespace
            WHERE n.nspname = 'public'
              AND c.relkind IN ('r', 'p')
              AND NOT c.relispartition
            """
        )
        actual_tables = {row[0] for row in cur.fetchall()}
        assert expected_tables.issubset(actual_tables), f"Missing tables: {expected_tables - actual_tables}"
        assert len(expected_tables) == 22

        cur.execute("SELECT extname FROM pg_extension WHERE extname IN ('pgcrypto','vector','pg_trgm','btree_gist')")
        exts = {row[0] for row in cur.fetchall()}
        assert exts == {"pgcrypto", "vector", "pg_trgm", "btree_gist"}

        cur.execute("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = 'lexvault_app'")
        rolsuper, rolbypassrls = cur.fetchone()
        assert rolsuper is False
        assert rolbypassrls is False


# ------------------------------------------------------------------------------
# 测试 2：未注入会话上下文时的 RLS 默认拒绝（Fail-Closed）
# ------------------------------------------------------------------------------
def test_02_rls_fail_closed_without_session_context():
    with connect_app() as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM cases")
        assert cur.fetchone()[0] == 0
        cur.execute("SELECT count(*) FROM document_chunks")
        assert cur.fetchone()[0] == 0


# ------------------------------------------------------------------------------
# 测试 3：RLS 保密墙（Chinese Wall）拦截未授权律师并保护绝密案件
# ------------------------------------------------------------------------------
def test_03_rls_chinese_wall_isolation():
    # 主办律师（张伟）同时可见案件 A 与绝密案件 B（含“3.85亿元”核心条款）
    with connect_app() as conn, conn.transaction(), conn.cursor() as cur:
        set_rls_context(cur, FIRM_ID, LAWYER_ZHANG, "PARTNER")
        cur.execute("SELECT raw_content FROM document_chunks")
        contents = [r[0] for r in cur.fetchall()]
        assert any("3.85亿元" in c for c in contents)
        assert any("45%的违约金" in c for c in contents)

    # 未授权执业律师（李敏）：即使 SQL 不带任何 WHERE 条件，也绝不会返回案件 B 的任何行！
    with connect_app() as conn, conn.transaction(), conn.cursor() as cur:
        set_rls_context(cur, FIRM_ID, LAWYER_LI, "ASSOCIATE")
        cur.execute("SELECT case_id::text, raw_content FROM document_chunks")
        rows = cur.fetchall()
        assert len(rows) >= 1
        assert all(r[0] != CASE_B_SECRET for r in rows)
        assert all("3.85亿元" not in r[1] for r in rows)
        assert all("Project Falcon" not in r[1] for r in rows)

    # 风控合规官（王合规）：可见非绝密案件 A 元数据，但对绝密案件 B 仍完全不可见（0 行）！
    with connect_app() as conn, conn.transaction(), conn.cursor() as cur:
        set_rls_context(cur, FIRM_ID, LAWYER_WANG, "RISK_OFFICER")
        cur.execute("SELECT case_id::text FROM cases")
        visible_cases = {r[0] for r in cur.fetchall()}
        assert CASE_A in visible_cases
        assert CASE_B_SECRET not in visible_cases
        cur.execute("SELECT count(*) FROM document_chunks WHERE case_id = %s", (CASE_B_SECRET,))
        assert cur.fetchone()[0] == 0


# ------------------------------------------------------------------------------
# 测试 4：连接池复用安全性（单物理连接复用 + SET LOCAL 事务级上下文）
# ------------------------------------------------------------------------------
def test_04_rls_connection_pool_reuse_zero_leakage():
    with connect_app() as conn:
        # 事务 1：已授权的主办律师读取绝密切片
        with conn.transaction(), conn.cursor() as cur:
            set_rls_context(cur, FIRM_ID, LAWYER_ZHANG, "PARTNER")
            cur.execute("SELECT count(*) FROM document_chunks WHERE case_id = %s", (CASE_B_SECRET,))
            assert cur.fetchone()[0] == 1

        # 事务 2：同一物理连接在不执行 SET LOCAL 的情况下被复用 -> 必须返回 0 行！
        with conn.transaction(), conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM document_chunks")
            assert cur.fetchone()[0] == 0

        # 事务 3：同一物理连接切换为未授权的李敏复用 -> 绝不可看到案件 B！
        with conn.transaction(), conn.cursor() as cur:
            set_rls_context(cur, FIRM_ID, LAWYER_LI, "ASSOCIATE")
            cur.execute("SELECT count(*) FROM document_chunks WHERE case_id = %s", (CASE_B_SECRET,))
            assert cur.fetchone()[0] == 0


# ------------------------------------------------------------------------------
# 测试 5：时态法条生效日期区间（daterange）排他约束（btree_gist）
# ------------------------------------------------------------------------------
def test_05_temporal_statute_exclusion_constraint():
    with connect_migrator() as conn:
        with pytest.raises(psycopg.errors.ExclusionViolation):
            with conn.transaction(), conn.cursor() as cur:
                cur.execute(
                    """
                    INSERT INTO statute_versions (
                        statute_id, version_tag, article_no, effective_period,
                        is_repealed, content, segmented_text, embedding
                    ) VALUES (
                        %s, '重叠测试版', '第四十七条', '[2025-01-01, 2026-01-01)'::daterange,
                        false, '非法重叠法条测试', '非法 重叠 法条', %s::vector
                    )
                    """,
                    (STATUTE_COMPANY, unit_vec_literal(10)),
                )


# ------------------------------------------------------------------------------
# 测试 6：多跳递归利益冲突核查、绝密案件脱敏与循环持股防死循环保护
# ------------------------------------------------------------------------------
def test_06_recursive_conflict_multihop_redaction_and_cycle():
    with connect_app() as conn:
        # 6a. 2 跳股权利益冲突：拟立项对手方 = 星河机器人（在办客户星河智能科技的控股子公司）
        with conn.transaction(), conn.cursor() as cur:
            set_rls_context(cur, FIRM_ID, LAWYER_LI, "ASSOCIATE")
            cur.execute(
                """
                SELECT result_status, created_case_id, conflict_paths
                FROM sp_check_and_create_case_conflict_safe(
                    %s, %s, %s, '测试二层关联冲突立项', 'COMMERCIAL_LITIGATION', %s, %s, false
                )
                """,
                (FIRM_ID, LAWYER_LI, f"LX-TEST-{uuid.uuid4().hex[:6]}", ENTITY_CHENXI, ENTITY_XINGHE_ROBOT),
            )
            status, created_id, paths = cur.fetchone()
            assert status == "CONFLICT_BLOCKED"
            assert created_id is None
            assert len(paths) >= 1
            assert paths[0]["hop_depth"] == 1  # 星河机器人 -> PARENT_SUBSIDIARY（母子控股） -> 星河智能科技

        # 6b. 绝密案件冲突脱敏（阻断立项冲突的同时，绝不泄露 Project Falcon 案件标题！）
        with conn.transaction(), conn.cursor() as cur:
            set_rls_context(cur, FIRM_ID, LAWYER_LI, "ASSOCIATE")
            cur.execute(
                """
                SELECT result_status, conflict_paths
                FROM sp_check_and_create_case_conflict_safe(
                    %s, %s, %s, '测试绝密案冲突脱敏', 'COMMERCIAL_LITIGATION', %s, %s, false
                )
                """,
                (FIRM_ID, LAWYER_LI, f"LX-TEST-{uuid.uuid4().hex[:6]}", ENTITY_CHENXI, ENTITY_LANJING),
            )
            status, paths = cur.fetchone()
            assert status == "CONFLICT_BLOCKED"
            assert paths[0]["case_title"] == "[绝密案件-按保密墙脱敏]"
            assert "Falcon" not in str(paths)

        # 6c. 循环持股关系图必须安全终止，避免触发无限递归
        created_cycle_id = None
        try:
            with conn.transaction(), conn.cursor() as cur:
                set_rls_context(cur, FIRM_ID, LAWYER_LI, "ASSOCIATE")
                cur.execute(
                    """
                    SELECT result_status, created_case_id
                    FROM sp_check_and_create_case_conflict_safe(
                        %s, %s, %s, '测试循环持股防死循环', 'CORPORATE_ADVISORY', %s, %s, false
                    )
                    """,
                    (FIRM_ID, LAWYER_LI, f"LX-CYC-{uuid.uuid4().hex[:6]}", ENTITY_CYCLE_A, ENTITY_CYCLE_B),
                )
                status, created_cycle_id = cur.fetchone()
                assert status == "CLEAR"
                assert created_cycle_id is not None
        finally:
            if created_cycle_id is not None:
                with connect_migrator() as mconn, mconn.transaction(), mconn.cursor() as mcur:
                    mcur.execute("DELETE FROM cases WHERE case_id = %s", (created_cycle_id,))


# ------------------------------------------------------------------------------
# 测试 7：pg_advisory_xact_lock 事务咨询锁保护下的并发双向对立立项
# ------------------------------------------------------------------------------
def test_07_concurrent_opposite_side_intake_advisory_lock():
    barrier = threading.Barrier(2)
    created_ids: list[str] = []

    def worker(lawyer_id: str, role: str, client_id: str, opp_id: str) -> str:
        with connect_app() as conn, conn.transaction(), conn.cursor() as cur:
            set_rls_context(cur, FIRM_ID, lawyer_id, role)
            barrier.wait(timeout=5)
            cur.execute(
                """
                SELECT result_status, created_case_id
                FROM sp_check_and_create_case_conflict_safe(
                    %s, %s, %s, '并发对立立项压测案', 'COMMERCIAL_LITIGATION', %s, %s, false
                )
                """,
                (FIRM_ID, lawyer_id, f"LX-CONC-{uuid.uuid4().hex[:8]}", client_id, opp_id),
            )
            status, cid = cur.fetchone()
            if cid is not None:
                created_ids.append(str(cid))
            return status

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            f1 = pool.submit(worker, LAWYER_ZHANG, "PARTNER", ENTITY_CHENXI, ENTITY_DINGSHENG)
            f2 = pool.submit(worker, LAWYER_LI, "ASSOCIATE", ENTITY_DINGSHENG, ENTITY_CHENXI)
            results = sorted([f1.result(timeout=10), f2.result(timeout=10)])
        assert results == ["CLEAR", "CONFLICT_BLOCKED"], f"Expected 1 CLEAR + 1 CONFLICT_BLOCKED, got {results}"
    finally:
        if created_ids:
            with connect_migrator() as conn, conn.transaction(), conn.cursor() as cur:
                for cid in created_ids:
                    cur.execute("DELETE FROM cases WHERE case_id = %s", (cid,))


# ------------------------------------------------------------------------------
# 测试 8：收款核销并发防超收、幂等重放、流水不可变性与红冲冲正
# ------------------------------------------------------------------------------
def test_08_payment_concurrency_idempotency_immutability_and_red_ink():
    # 创建一张金额为 100,000.00 的隔离测试应收账单
    inv_id = str(uuid.uuid4())
    with connect_migrator() as conn, conn.transaction(), conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO fee_invoices (invoice_id, firm_id, case_id, invoice_no, total_amount, paid_amount, status, due_date)
            VALUES (%s, %s, %s, %s, 100000.00, 0.00, 'ISSUED', '2026-12-31')
            """,
            (inv_id, FIRM_ID, CASE_A, f"INV-TEST-{uuid.uuid4().hex[:8]}"),
        )

    barrier = threading.Barrier(2)

    def try_pay(idem_key: str) -> tuple[str, str | None]:
        try:
            with connect_app() as conn, conn.transaction(), conn.cursor() as cur:
                set_rls_context(cur, FIRM_ID, LAWYER_ZHANG, "PARTNER")
                barrier.wait(timeout=5)
                cur.execute(
                    "SELECT ledger_id::text, invoice_status, new_paid_amount FROM sp_allocate_payment(%s,%s,70000.00,%s,%s,'并发核销测试')",
                    (FIRM_ID, inv_id, idem_key, LAWYER_ZHANG),
                )
                row = cur.fetchone()
                return ("OK", row[0])
        except psycopg.errors.RaiseException as exc:
            assert "OVERPAYMENT_BLOCKED" in str(exc)
            return ("BLOCKED", None)

    idem1 = f"IDEM-{uuid.uuid4().hex}"
    idem2 = f"IDEM-{uuid.uuid4().hex}"
    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(try_pay, idem1)
        f2 = pool.submit(try_pay, idem2)
        r1 = f1.result(timeout=10)
        r2 = f2.result(timeout=10)

    outcomes = sorted([r1[0], r2[0]])
    assert outcomes == ["BLOCKED", "OK"], f"Overpayment concurrency failed: {outcomes}"
    winner_ledger_id = r1[1] or r2[1]
    winner_idem = idem1 if r1[1] else idem2

    # 幂等重放必须成功返回原流水，且绝不重复扣款入账
    with connect_app() as conn, conn.transaction(), conn.cursor() as cur:
        set_rls_context(cur, FIRM_ID, LAWYER_ZHANG, "PARTNER")
        cur.execute(
            "SELECT ledger_id::text, new_paid_amount, was_idempotent FROM sp_allocate_payment(%s,%s,70000.00,%s,%s,'重放')",
            (FIRM_ID, inv_id, winner_idem, LAWYER_ZHANG),
        )
        lid, paid, was_idem = cur.fetchone()
        assert lid == winner_ledger_id
        assert float(paid) == 70000.00
        assert was_idem is True

    # 不可变性校验 1：运行时角色 lexvault_app 无 UPDATE/DELETE 权限
    with connect_app() as conn:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with conn.transaction(), conn.cursor() as cur:
                cur.execute("DELETE FROM payment_ledger WHERE ledger_id = %s", (winner_ledger_id,))

    # 不可变性校验 2：即便高权限账号 migrator 也会被 BEFORE UPDATE/DELETE 触发器硬拦截！
    with connect_migrator() as conn:
        with pytest.raises(psycopg.errors.RaiseException, match="AUDIT_VIOLATION"):
            with conn.transaction(), conn.cursor() as cur:
                cur.execute("UPDATE payment_ledger SET amount = 1.00 WHERE ledger_id = %s", (winner_ledger_id,))

    # 红冲冲正将应收账单已付金额回滚至 0.00、状态恢复为 ISSUED
    with connect_app() as conn, conn.transaction(), conn.cursor() as cur:
        set_rls_context(cur, FIRM_ID, LAWYER_ZHANG, "PARTNER")
        cur.execute(
            "SELECT reversal_ledger_id::text, invoice_status, new_paid_amount FROM sp_reverse_payment(%s,%s,%s,%s,'录入金额有误红冲')",
            (FIRM_ID, winner_ledger_id, f"REV-{uuid.uuid4().hex}", LAWYER_ZHANG),
        )
        rev_id, inv_status, new_paid = cur.fetchone()
        assert rev_id is not None
        assert inv_status == "ISSUED"
        assert float(new_paid) == 0.00

    # 对同一笔原始收款发起二次红冲必须失败（受部分唯一索引硬拦截！）
    with connect_app() as conn:
        with pytest.raises(psycopg.errors.UniqueViolation):
            with conn.transaction(), conn.cursor() as cur:
                set_rls_context(cur, FIRM_ID, LAWYER_ZHANG, "PARTNER")
                cur.execute(
                    "SELECT * FROM sp_reverse_payment(%s,%s,%s,%s,'重复红冲拦截测试')",
                    (FIRM_ID, winner_ledger_id, f"REV2-{uuid.uuid4().hex}", LAWYER_ZHANG),
                )


# ------------------------------------------------------------------------------
# 测试 9：单 SQL 时态混合法律检索（hybrid_legal_search）+ RLS 强制隔离
# ------------------------------------------------------------------------------
def test_09_hybrid_legal_search_temporal_and_rls():
    vec_company_law = unit_vec_literal(10)
    vec_secret_case = unit_vec_literal(2)

    # 9a. 基准日为 2023-05-01 -> 仅召回 2018 修正版公司法（排除尚未生效的 2023 修订版！）
    with connect_app() as conn, conn.transaction(), conn.cursor() as cur:
        set_rls_context(cur, FIRM_ID, LAWYER_ZHANG, "PARTNER")
        cur.execute(
            "SELECT citation_label, content FROM hybrid_legal_search(NULL, '注册资本 认缴 期限', %s::vector, '2023-05-01', 5, true)",
            (vec_company_law,),
        )
        labels_2023 = [r[0] for r in cur.fetchall()]
        assert any("2018修正版" in l for l in labels_2023)
        assert not any("2023修订版" in l for l in labels_2023)

    # 9b. 基准日为 2025-05-01 -> 仅召回 2023 修订版公司法（5 年内缴足，排除已废止的 2018 版！）
    with connect_app() as conn, conn.transaction(), conn.cursor() as cur:
        set_rls_context(cur, FIRM_ID, LAWYER_ZHANG, "PARTNER")
        cur.execute(
            "SELECT citation_label, content FROM hybrid_legal_search(NULL, '注册资本 认缴 期限', %s::vector, '2025-05-01', 5, true)",
            (vec_company_law,),
        )
        labels_2025 = [r[0] for r in cur.fetchall()]
        assert any("2023修订版" in l for l in labels_2025)
        assert not any("2018修正版" in l for l in labels_2025)

    # 9c. 未授权的李敏调用 hybrid_legal_search 指定查询绝密案件 B -> 必须返回 0 条命中！
    with connect_app() as conn, conn.transaction(), conn.cursor() as cur:
        set_rls_context(cur, FIRM_ID, LAWYER_LI, "ASSOCIATE")
        cur.execute(
            "SELECT source_type, content FROM hybrid_legal_search(%s, '并购 报价 3.85亿元 Project Falcon', %s::vector, '2026-12-07', 5, false)",
            (CASE_B_SECRET, vec_secret_case),
        )
        hits = cur.fetchall()
        assert hits == [], f"RLS breach inside hybrid_legal_search! Got: {hits}"


# ------------------------------------------------------------------------------
# 测试 10：按月范围分区（Range Partition）路由/裁剪 + 物化视图 CONCURRENTLY 无锁刷新
# ------------------------------------------------------------------------------
def test_10_partition_routing_pruning_and_concurrent_mv_refresh():
    with connect_migrator() as conn:
        with conn.transaction(), conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM audit_trace_logs_2026_05")
            assert cur.fetchone()[0] >= 1
            cur.execute("SELECT count(*) FROM audit_trace_logs_2026_12")
            assert cur.fetchone()[0] >= 1

            # 验证分区裁剪（Partition Pruning）仅扫描 2026_12 分区而不触碰其他月份分区
            cur.execute(
                """
                EXPLAIN (FORMAT TEXT)
                SELECT * FROM audit_trace_logs
                WHERE created_at >= '2026-12-01 00:00:00+08'
                  AND created_at <  '2027-01-01 00:00:00+08'
                """
            )
            plan = "\n".join(r[0] for r in cur.fetchall())
            assert "audit_trace_logs_2026_12" in plan
            assert "audit_trace_logs_2026_05" not in plan

        # CONCURRENTLY 无锁刷新必须在显式事务块之外执行（autocommit=True）
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY mv_firm_kpi_summary")
            cur.execute("SELECT lawyer_name, total_cases, total_billable_hours FROM mv_firm_kpi_summary WHERE lawyer_id = %s", (LAWYER_ZHANG,))
            row = cur.fetchone()
            assert row is not None
            assert row[0] == "张伟"
            assert row[1] >= 2
            assert float(row[2]) >= 3.50


# ------------------------------------------------------------------------------
# 测试 11：V010 安全加固（防越权提权/上下文强制）与 KPI 合同总额聚合准确性
# ------------------------------------------------------------------------------
def test_11_v010_rls_escalation_blocked_and_kpi_accuracy():
    # 11a. 未授权执业律师（李敏）无法通过向 case_members 插入记录自行加入绝密案件 B
    with connect_app() as conn:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with conn.transaction(), conn.cursor() as cur:
                set_rls_context(cur, FIRM_ID, LAWYER_LI, "ASSOCIATE")
                cur.execute(
                    """
                    INSERT INTO case_members (case_id, lawyer_id, firm_id, member_role, can_view_finance)
                    VALUES (%s, %s, %s, 'OBSERVER', false)
                    """,
                    (CASE_B_SECRET, LAWYER_LI, FIRM_ID),
                )

    # 11b. 以 lexvault_app 身份在未注入 RLS 上下文时调用 SECURITY DEFINER 利冲存储过程必须默认拒绝（Fail-Closed）！
    with connect_app() as conn:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with conn.transaction(), conn.cursor() as cur:
                cur.execute(
                    """
                    SELECT * FROM sp_check_and_create_case_conflict_safe(
                        %s, %s, %s, '未注入上下文越权探测', 'COMMERCIAL_LITIGATION', %s, %s, false
                    )
                    """,
                    (FIRM_ID, LAWYER_LI, f"LX-NOCTX-{uuid.uuid4().hex[:6]}", ENTITY_CHENXI, ENTITY_DINGSHENG),
                )

    # 11c. 未授权律师（李敏）无法对绝密案件 B 下的应收账单执行收款核销
    secret_inv_id = str(uuid.uuid4())
    with connect_migrator() as conn, conn.transaction(), conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO fee_invoices (invoice_id, firm_id, case_id, invoice_no, total_amount, paid_amount, status, due_date)
            VALUES (%s, %s, %s, %s, 50000.00, 0.00, 'ISSUED', '2026-12-31')
            """,
            (secret_inv_id, FIRM_ID, CASE_B_SECRET, f"INV-SEC-{uuid.uuid4().hex[:8]}"),
        )
    try:
        with connect_app() as conn:
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                with conn.transaction(), conn.cursor() as cur:
                    set_rls_context(cur, FIRM_ID, LAWYER_LI, "ASSOCIATE")
                    cur.execute(
                        "SELECT * FROM sp_allocate_payment(%s, %s, 1000.00, %s, %s, '越权核销测试')",
                        (FIRM_ID, secret_inv_id, f"IDEM-SEC-{uuid.uuid4().hex}", LAWYER_LI),
                    )
    finally:
        with connect_migrator() as conn, conn.transaction(), conn.cursor() as cur:
            cur.execute("DELETE FROM fee_invoices WHERE invoice_id = %s", (secret_inv_id,))

    # 11d. mv_firm_kpi_summary 必须准确累加等额合同金额，不再受 SUM(DISTINCT) 去重吞并影响
    with connect_migrator() as conn:
        conn.autocommit = True
        with conn.cursor() as cur:
            cur.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY mv_firm_kpi_summary")
            cur.execute(
                """
                SELECT COALESCE(SUM(ba.contract_amount), 0)
                FROM billing_agreements ba
                JOIN cases c ON c.case_id = ba.case_id
                WHERE c.lead_lawyer_id = %s
                """,
                (LAWYER_ZHANG,),
            )
            exact_sum = float(cur.fetchone()[0])
            cur.execute(
                "SELECT total_contract_amount FROM mv_firm_kpi_summary WHERE lawyer_id = %s",
                (LAWYER_ZHANG,),
            )
            mv_sum = float(cur.fetchone()[0])
            assert abs(mv_sum - exact_sum) < 0.01, f"MV contract mismatch: mv={mv_sum} vs exact={exact_sum}"
