"""
LexVault Sprint 1 — PostgreSQL 17 Database Kernel Automated Verification Suite
Tests:
  1. Schema integrity: all 22 tables, MV, 4 extensions, and non-privileged role
  2. RLS fail-closed behavior without SET LOCAL context
  3. RLS Chinese Wall isolation across Lead / Unauthorized Associate / Risk Officer
  4. RLS connection-pool reuse safety (single physical connection, zero context leak)
  5. Temporal statute daterange exclusion constraint (btree_gist)
  6. Multi-hop WITH RECURSIVE conflict check, confidential redaction, & cycle safety
  7. Concurrent opposite-side case intake protected by pg_advisory_xact_lock
  8. Concurrent payment allocation (FOR UPDATE), idempotency, immutability & red-ink reversal
  9. Single-SQL hybrid_legal_search() temporal filtering + RLS enforcement
 10. Monthly Range Partition routing/pruning + CONCURRENTLY materialized view refresh

Run:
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
LAWYER_ZHANG = "22222222-2222-2222-2222-222222222201"  # PARTNER, member of Case A & Confidential Case B
LAWYER_LI = "22222222-2222-2222-2222-222222222202"     # ASSOCIATE, member of Case A ONLY
LAWYER_WANG = "22222222-2222-2222-2222-222222222203"   # RISK_OFFICER, NOT in Case B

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
# Test 1: Schema integrity (22 tables, MV, 4 extensions, non-privileged role)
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
# Test 2: RLS Fail-Closed without session context
# ------------------------------------------------------------------------------
def test_02_rls_fail_closed_without_session_context():
    with connect_app() as conn, conn.cursor() as cur:
        cur.execute("SELECT count(*) FROM cases")
        assert cur.fetchone()[0] == 0
        cur.execute("SELECT count(*) FROM document_chunks")
        assert cur.fetchone()[0] == 0


# ------------------------------------------------------------------------------
# Test 3: RLS Chinese Wall blocks unauthorized lawyer & protects confidential案
# ------------------------------------------------------------------------------
def test_03_rls_chinese_wall_isolation():
    # Lead lawyer (张伟) sees BOTH Case A and Confidential Case B ("3.85亿元")
    with connect_app() as conn, conn.transaction(), conn.cursor() as cur:
        set_rls_context(cur, FIRM_ID, LAWYER_ZHANG, "PARTNER")
        cur.execute("SELECT raw_content FROM document_chunks")
        contents = [r[0] for r in cur.fetchall()]
        assert any("3.85亿元" in c for c in contents)
        assert any("45%的违约金" in c for c in contents)

    # Unauthorized associate (李敏): even with NO WHERE clause, zero rows from Case B!
    with connect_app() as conn, conn.transaction(), conn.cursor() as cur:
        set_rls_context(cur, FIRM_ID, LAWYER_LI, "ASSOCIATE")
        cur.execute("SELECT case_id::text, raw_content FROM document_chunks")
        rows = cur.fetchall()
        assert len(rows) >= 1
        assert all(r[0] != CASE_B_SECRET for r in rows)
        assert all("3.85亿元" not in r[1] for r in rows)
        assert all("Project Falcon" not in r[1] for r in rows)

    # Risk officer (王合规): sees non-confidential Case A metadata, still ZERO confidential Case B!
    with connect_app() as conn, conn.transaction(), conn.cursor() as cur:
        set_rls_context(cur, FIRM_ID, LAWYER_WANG, "RISK_OFFICER")
        cur.execute("SELECT case_id::text FROM cases")
        visible_cases = {r[0] for r in cur.fetchall()}
        assert CASE_A in visible_cases
        assert CASE_B_SECRET not in visible_cases
        cur.execute("SELECT count(*) FROM document_chunks WHERE case_id = %s", (CASE_B_SECRET,))
        assert cur.fetchone()[0] == 0


# ------------------------------------------------------------------------------
# Test 4: Connection pool reuse safety (single physical connection, SET LOCAL)
# ------------------------------------------------------------------------------
def test_04_rls_connection_pool_reuse_zero_leakage():
    with connect_app() as conn:
        # Tx 1: Authorized lead lawyer reads secret
        with conn.transaction(), conn.cursor() as cur:
            set_rls_context(cur, FIRM_ID, LAWYER_ZHANG, "PARTNER")
            cur.execute("SELECT count(*) FROM document_chunks WHERE case_id = %s", (CASE_B_SECRET,))
            assert cur.fetchone()[0] == 1

        # Tx 2: Same physical connection reused WITHOUT SET LOCAL -> must be 0 rows!
        with conn.transaction(), conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM document_chunks")
            assert cur.fetchone()[0] == 0

        # Tx 3: Same physical connection reused as unauthorized 李敏 -> must NOT see Case B!
        with conn.transaction(), conn.cursor() as cur:
            set_rls_context(cur, FIRM_ID, LAWYER_LI, "ASSOCIATE")
            cur.execute("SELECT count(*) FROM document_chunks WHERE case_id = %s", (CASE_B_SECRET,))
            assert cur.fetchone()[0] == 0


# ------------------------------------------------------------------------------
# Test 5: Temporal statute daterange exclusion constraint (btree_gist)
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
# Test 6: Multi-hop recursive conflict check, confidential redaction, & cycle safety
# ------------------------------------------------------------------------------
def test_06_recursive_conflict_multihop_redaction_and_cycle():
    with connect_app() as conn:
        # 6a. 2-hop equity conflict: Opponent = 星河机器人 (subsidiary of active client 星河智能科技)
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
            assert paths[0]["hop_depth"] == 1  # 星河机器人 -> PARENT_SUBSIDIARY -> 星河智能科技

        # 6b. Confidential case conflict redaction (blocks conflict WITHOUT leaking Project Falcon title!)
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

        # 6c. Circular shareholding graph terminates safely without infinite recursion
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
# Test 7: Concurrent opposite-side intake under pg_advisory_xact_lock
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
# Test 8: Payment allocation concurrency, idempotency, immutability, & red-ink reversal
# ------------------------------------------------------------------------------
def test_08_payment_concurrency_idempotency_immutability_and_red_ink():
    # Create isolated test invoice of 100,000.00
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

    # Idempotency replay must succeed without double-charging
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

    # Immutability check 1: lexvault_app lacks UPDATE/DELETE privilege
    with connect_app() as conn:
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            with conn.transaction(), conn.cursor() as cur:
                cur.execute("DELETE FROM payment_ledger WHERE ledger_id = %s", (winner_ledger_id,))

    # Immutability check 2: even migrator is blocked by BEFORE UPDATE/DELETE trigger!
    with connect_migrator() as conn:
        with pytest.raises(psycopg.errors.RaiseException, match="AUDIT_VIOLATION"):
            with conn.transaction(), conn.cursor() as cur:
                cur.execute("UPDATE payment_ledger SET amount = 1.00 WHERE ledger_id = %s", (winner_ledger_id,))

    # Red-ink reversal rolls invoice back to 0.00 / ISSUED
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

    # Second reversal on the same receipt must fail (partial unique index!)
    with connect_app() as conn:
        with pytest.raises(psycopg.errors.UniqueViolation):
            with conn.transaction(), conn.cursor() as cur:
                set_rls_context(cur, FIRM_ID, LAWYER_ZHANG, "PARTNER")
                cur.execute(
                    "SELECT * FROM sp_reverse_payment(%s,%s,%s,%s,'重复红冲拦截测试')",
                    (FIRM_ID, winner_ledger_id, f"REV2-{uuid.uuid4().hex}", LAWYER_ZHANG),
                )


# ------------------------------------------------------------------------------
# Test 9: Single-SQL Temporal Hybrid Legal Search + RLS Enforcement
# ------------------------------------------------------------------------------
def test_09_hybrid_legal_search_temporal_and_rls():
    vec_company_law = unit_vec_literal(10)
    vec_secret_case = unit_vec_literal(2)

    # 9a. As of 2023-05-01 -> retrieves 2018 Company Law ONLY (excludes 2023 Revision!)
    with connect_app() as conn, conn.transaction(), conn.cursor() as cur:
        set_rls_context(cur, FIRM_ID, LAWYER_ZHANG, "PARTNER")
        cur.execute(
            "SELECT citation_label, content FROM hybrid_legal_search(NULL, '注册资本 认缴 期限', %s::vector, '2023-05-01', 5, true)",
            (vec_company_law,),
        )
        labels_2023 = [r[0] for r in cur.fetchall()]
        assert any("2018修正版" in l for l in labels_2023)
        assert not any("2023修订版" in l for l in labels_2023)

    # 9b. As of 2025-05-01 -> retrieves 2023 Company Law (5年内缴足) ONLY (excludes repealed 2018!)
    with connect_app() as conn, conn.transaction(), conn.cursor() as cur:
        set_rls_context(cur, FIRM_ID, LAWYER_ZHANG, "PARTNER")
        cur.execute(
            "SELECT citation_label, content FROM hybrid_legal_search(NULL, '注册资本 认缴 期限', %s::vector, '2025-05-01', 5, true)",
            (vec_company_law,),
        )
        labels_2025 = [r[0] for r in cur.fetchall()]
        assert any("2023修订版" in l for l in labels_2025)
        assert not any("2018修正版" in l for l in labels_2025)

    # 9c. Unauthorized 李敏 calling hybrid_legal_search targeting secret Case B -> ZERO Case B hits!
    with connect_app() as conn, conn.transaction(), conn.cursor() as cur:
        set_rls_context(cur, FIRM_ID, LAWYER_LI, "ASSOCIATE")
        cur.execute(
            "SELECT source_type, content FROM hybrid_legal_search(%s, '并购 报价 3.85亿元 Project Falcon', %s::vector, '2026-12-07', 5, false)",
            (CASE_B_SECRET, vec_secret_case),
        )
        hits = cur.fetchall()
        assert hits == [], f"RLS breach inside hybrid_legal_search! Got: {hits}"


# ------------------------------------------------------------------------------
# Test 10: Monthly Range Partition routing/pruning + CONCURRENTLY MV Refresh
# ------------------------------------------------------------------------------
def test_10_partition_routing_pruning_and_concurrent_mv_refresh():
    with connect_migrator() as conn:
        with conn.transaction(), conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM audit_trace_logs_2026_05")
            assert cur.fetchone()[0] >= 1
            cur.execute("SELECT count(*) FROM audit_trace_logs_2026_12")
            assert cur.fetchone()[0] >= 1

            # Verify Partition Pruning touches only 2026_12 partition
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

        # CONCURRENTLY refresh must execute outside explicit transaction block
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
# Test 11: V010 Security Hardening & KPI Contract Aggregation Accuracy
# ------------------------------------------------------------------------------
def test_11_v010_rls_escalation_blocked_and_kpi_accuracy():
    # 11a. Unauthorized associate (李敏) CANNOT self-enroll into confidential Case B via case_members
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

    # 11b. Unset RLS context calling SECURITY DEFINER conflict proc as lexvault_app MUST fail closed!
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

    # 11c. Unauthorized lawyer (李敏) CANNOT allocate payment to confidential Case B invoice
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

    # 11d. mv_firm_kpi_summary sums identical contract amounts without SUM(DISTINCT) collapse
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
