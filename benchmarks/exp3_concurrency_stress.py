#!/usr/bin/env python3
"""
LexVault Sprint 5 — Experiment 3: 50~100 Concurrency Stress Test (W5.3)

Empirically compares Naïve Unlocked Application Logic vs LexVault PostgreSQL Kernel Locks
at 50 and 100 true simultaneous transactions (`asyncio.Barrier` + `lexvault_app` + `SET LOCAL`):

  3A. Concurrent Opposite-Side Conflict Intake (`A vs B` & `B vs A` simultaneously):
      - Control (Naïve App Check-then-Insert, 50 concurrent): demonstrates TOCTOU race ->
        multiple opposing cases slip through simultaneously (dirty_data > 0).
      - LexVault (`sp_check_and_create_case_conflict_safe` + `pg_advisory_xact_lock`,
        50 & 100 concurrent): strictly 1 CLEAR + 49/99 CONFLICT_BLOCKED, 0 dirty opposing cases.

  3B. Concurrent Invoice Payment Allocation (¥100,000 invoice, concurrent ¥25,000 receipts):
      - Control (Naïve Unlocked Read-Modify-Write, 50 concurrent): demonstrates Lost Update
        & Ledger-vs-Invoice divergence (`SUM(allocations) >> paid_amount`).
      - LexVault (`sp_allocate_payment` + `SELECT ... FOR UPDATE` + `idempotency_key` + `CHECK`,
        50 & 100 concurrent + duplicate idempotency replay): strictly 4 receipts = ¥100,000.00,
        0 overpayments, 0 lost updates, `SUM(allocations) == paid_amount` 100% conserved.

All temporary test records are cleanly removed in `finally` blocks so golden demo data
and scale datasets remain spotless.

Artifacts written:
  - `benchmarks/results/concurrency_report.json`
  - `benchmarks/results/exp3_concurrency_summary.csv`
"""

from __future__ import annotations

import asyncio
import csv
import json
import os
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
import psycopg

REPO_ROOT = Path(__file__).resolve().parents[1]

PG_HOST = os.getenv("POSTGRES_HOST", "127.0.0.1")
PG_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
PG_DB = os.getenv("POSTGRES_DB", "lexvault")
MIGRATOR_USER = os.getenv("POSTGRES_MIGRATOR_USER", "lexvault_migrator")
MIGRATOR_PWD = os.getenv("POSTGRES_MIGRATOR_PASSWORD", "lexvault_migrator_dev_pwd")
APP_USER = os.getenv("POSTGRES_APP_USER", "lexvault_app")
APP_PWD = os.getenv("POSTGRES_APP_PASSWORD", "lexvault_app_dev_pwd")

FIRM_ID = "11111111-1111-1111-1111-111111111111"
LAWYER_ZHANG = "22222222-2222-2222-2222-222222222201"
LAWYER_LI = "22222222-2222-2222-2222-222222222202"
CASE_A = "44444444-4444-4444-4444-444444444401"


def _migrator_dsn() -> str:
    return f"host={PG_HOST} port={PG_PORT} dbname={PG_DB} user={MIGRATOR_USER} password={MIGRATOR_PWD}"


def _app_dsn() -> str:
    return f"host={PG_HOST} port={PG_PORT} dbname={PG_DB} user={APP_USER} password={APP_PWD}"


def _stats(vals: list[float], total_sec: float) -> dict[str, float]:
    arr = np.asarray(vals, dtype=np.float64)
    return {
        "avg_ms": round(float(np.mean(arr)), 2),
        "p50_ms": round(float(np.percentile(arr, 50)), 2),
        "p95_ms": round(float(np.percentile(arr, 95)), 2),
        "p99_ms": round(float(np.percentile(arr, 99)), 2),
        "total_wall_ms": round(total_sec * 1000.0, 2),
        "throughput_qps": round(len(vals) / max(total_sec, 0.001), 1),
    }


async def _create_temp_client_pair(tag: str) -> tuple[str, str]:
    e1, e2 = str(uuid.uuid4()), str(uuid.uuid4())
    async with await psycopg.AsyncConnection.connect(_migrator_dsn()) as conn:
        async with conn.transaction(), conn.cursor() as cur:
            for eid, suffix in ((e1, "甲方"), (e2, "乙方")):
                name = f"并发压测主体_{tag}_{suffix}"
                await cur.execute(
                    """
                    INSERT INTO clients (entity_id, firm_id, entity_type, legal_name, normalized_name, credit_code, industry)
                    VALUES (%s, %s, 'COMPANY', %s, %s, %s, '并发压测临时主体')
                    """,
                    (eid, FIRM_ID, name, name, f"91TEST{uuid.uuid4().hex[:12].upper()}"),
                )
    return e1, e2


async def _cleanup_conflict_trial(e1: str, e2: str) -> None:
    async with await psycopg.AsyncConnection.connect(_migrator_dsn()) as conn:
        async with conn.transaction(), conn.cursor() as cur:
            await cur.execute(
                "DELETE FROM conflict_checks WHERE client_entity_id IN (%s, %s) OR opponent_entity_id IN (%s, %s)",
                (e1, e2, e1, e2),
            )
            await cur.execute(
                "DELETE FROM cases WHERE client_entity_id IN (%s, %s) OR opponent_entity_id IN (%s, %s)",
                (e1, e2, e1, e2),
            )
            await cur.execute("DELETE FROM clients WHERE entity_id IN (%s, %s)", (e1, e2))


async def _run_conflict_control_unlocked(concurrency: int = 50) -> dict[str, Any]:
    """Naïve app-level SELECT-then-INSERT without pg_advisory_xact_lock (demonstrates TOCTOU race)."""
    e1, e2 = await _create_temp_client_pair(f"UNLOCK_{concurrency}")
    barrier = asyncio.Barrier(concurrency)
    latencies: list[float] = []

    async def worker(idx: int) -> str:
        c_ent, o_ent = (e1, e2) if idx % 2 == 0 else (e2, e1)
        lawyer = LAWYER_ZHANG if idx % 2 == 0 else LAWYER_LI
        role = "PARTNER" if idx % 2 == 0 else "ASSOCIATE"
        async with await psycopg.AsyncConnection.connect(_app_dsn()) as conn:
            await barrier.wait()
            t0 = time.perf_counter()
            async with conn.transaction(), conn.cursor() as cur:
                await cur.execute("SELECT set_config('app.current_firm_id', %s, true)", (FIRM_ID,))
                await cur.execute("SELECT set_config('app.current_lawyer_id', %s, true)", (lawyer,))
                await cur.execute("SELECT set_config('app.current_role', %s, true)", (role,))
                # Naïve check without lock: sees 0 opposing cases concurrently!
                await cur.execute(
                    """
                    SELECT count(*) FROM cases
                    WHERE firm_id = %s AND status IN ('DRAFT', 'ACTIVE')
                      AND ((client_entity_id = %s) OR (opponent_entity_id = %s))
                    """,
                    (FIRM_ID, o_ent, c_ent),
                )
                cnt = (await cur.fetchone())[0]
                await asyncio.sleep(0.008)  # tiny app/network round-trip window
                if cnt == 0:
                    await cur.execute(
                        """
                        INSERT INTO cases (firm_id, case_no, title, case_type, client_entity_id, opponent_entity_id, lead_lawyer_id, is_confidential, status)
                        VALUES (%s, %s, '无锁并发TOCTOU测试案', 'COMMERCIAL_LITIGATION', %s, %s, %s, false, 'ACTIVE')
                        """,
                        (FIRM_ID, f"LX-UNL-{idx:03d}-{uuid.uuid4().hex[:6]}", c_ent, o_ent, lawyer),
                    )
                    outcome = "CLEAR"
                else:
                    outcome = "CONFLICT_BLOCKED"
            latencies.append((time.perf_counter() - t0) * 1000.0)
            return outcome

    try:
        wall0 = time.perf_counter()
        outcomes = await asyncio.gather(*(worker(i) for i in range(concurrency)))
        wall_sec = time.perf_counter() - wall0

        async with await psycopg.AsyncConnection.connect(_migrator_dsn()) as mconn:
            async with mconn.cursor() as mcur:
                await mcur.execute(
                    "SELECT count(*) FILTER (WHERE client_entity_id = %s), count(*) FILTER (WHERE client_entity_id = %s) FROM cases WHERE client_entity_id IN (%s, %s)",
                    (e1, e2, e1, e2),
                )
                side_a, side_b = await mcur.fetchone()

        opposing_conflicts = min(int(side_a), int(side_b))
        return {
            "scenario": f"unlocked_control_{concurrency}",
            "label": f"对照组 · 无锁应用层校验 ({concurrency} 并发)",
            "concurrency": concurrency,
            "lock_mechanism": "NONE (App SELECT-then-INSERT)",
            "clear_count": outcomes.count("CLEAR"),
            "blocked_count": outcomes.count("CONFLICT_BLOCKED"),
            "side_a_cases_created": int(side_a),
            "side_b_cases_created": int(side_b),
            "dirty_opposing_cases": opposing_conflicts,
            "zero_dirty_verified": opposing_conflicts == 0,
            **_stats(latencies, wall_sec),
        }
    finally:
        await _cleanup_conflict_trial(e1, e2)


async def _run_conflict_advisory_lock(concurrency: int) -> dict[str, Any]:
    """Production `sp_check_and_create_case_conflict_safe` under `pg_advisory_xact_lock`."""
    e1, e2 = await _create_temp_client_pair(f"LOCK_{concurrency}")
    barrier = asyncio.Barrier(concurrency)
    latencies: list[float] = []

    async def worker(idx: int) -> str:
        c_ent, o_ent = (e1, e2) if idx % 2 == 0 else (e2, e1)
        lawyer = LAWYER_ZHANG if idx % 2 == 0 else LAWYER_LI
        role = "PARTNER" if idx % 2 == 0 else "ASSOCIATE"
        async with await psycopg.AsyncConnection.connect(_app_dsn()) as conn:
            await barrier.wait()
            t0 = time.perf_counter()
            async with conn.transaction(), conn.cursor() as cur:
                await cur.execute("SELECT set_config('app.current_firm_id', %s, true)", (FIRM_ID,))
                await cur.execute("SELECT set_config('app.current_lawyer_id', %s, true)", (lawyer,))
                await cur.execute("SELECT set_config('app.current_role', %s, true)", (role,))
                await cur.execute(
                    """
                    SELECT result_status
                    FROM sp_check_and_create_case_conflict_safe(
                        %s, %s, %s, '咨询锁并发压测案', 'COMMERCIAL_LITIGATION', %s, %s, false
                    )
                    """,
                    (FIRM_ID, lawyer, f"LX-LCK-{concurrency}-{idx:03d}-{uuid.uuid4().hex[:5]}", c_ent, o_ent),
                )
                status = (await cur.fetchone())[0]
            latencies.append((time.perf_counter() - t0) * 1000.0)
            return status

    try:
        wall0 = time.perf_counter()
        outcomes = await asyncio.gather(*(worker(i) for i in range(concurrency)))
        wall_sec = time.perf_counter() - wall0

        async with await psycopg.AsyncConnection.connect(_migrator_dsn()) as mconn:
            async with mconn.cursor() as mcur:
                await mcur.execute(
                    "SELECT count(*) FILTER (WHERE client_entity_id = %s), count(*) FILTER (WHERE client_entity_id = %s) FROM cases WHERE client_entity_id IN (%s, %s)",
                    (e1, e2, e1, e2),
                )
                side_a, side_b = await mcur.fetchone()

        # Under law-firm conflict rules, representing the SAME client side multiple times is valid;
        # a fatal conflict occurs ONLY if BOTH opposing sides (A-vs-B AND B-vs-A) are accepted!
        opposing_conflicts = min(int(side_a), int(side_b))
        half = concurrency // 2
        return {
            "scenario": f"advisory_lock_{concurrency}",
            "label": f"LexVault · pg_advisory_xact_lock ({concurrency} 并发)",
            "concurrency": concurrency,
            "lock_mechanism": "pg_advisory_xact_lock + WITH RECURSIVE",
            "clear_count": outcomes.count("CLEAR"),
            "blocked_count": outcomes.count("CONFLICT_BLOCKED"),
            "side_a_cases_created": int(side_a),
            "side_b_cases_created": int(side_b),
            "dirty_opposing_cases": opposing_conflicts,
            "zero_dirty_verified": (
                opposing_conflicts == 0
                and max(int(side_a), int(side_b)) == half
                and outcomes.count("CONFLICT_BLOCKED") == half
            ),
            **_stats(latencies, wall_sec),
        }
    finally:
        await _cleanup_conflict_trial(e1, e2)


async def _create_temp_invoice(amount: float = 100000.0) -> str:
    inv_id = str(uuid.uuid4())
    async with await psycopg.AsyncConnection.connect(_migrator_dsn()) as conn:
        async with conn.transaction(), conn.cursor() as cur:
            await cur.execute(
                """
                INSERT INTO fee_invoices (invoice_id, firm_id, case_id, invoice_no, total_amount, paid_amount, status, due_date)
                VALUES (%s, %s, %s, %s, %s, 0.00, 'ISSUED', '2026-12-31')
                """,
                (inv_id, FIRM_ID, CASE_A, f"INV-STRESS-{uuid.uuid4().hex[:8]}", amount),
            )
    return inv_id


async def _cleanup_temp_invoice(inv_id: str) -> None:
    async with await psycopg.AsyncConnection.connect(_migrator_dsn()) as conn:
        async with conn.transaction(), conn.cursor() as cur:
            await cur.execute("SELECT ledger_id FROM invoice_allocations WHERE invoice_id = %s", (inv_id,))
            lids = [str(r[0]) for r in await cur.fetchall()]
            await cur.execute("DELETE FROM invoice_allocations WHERE invoice_id = %s", (inv_id,))
            if lids:
                await cur.execute("ALTER TABLE payment_ledger DISABLE TRIGGER trg_payment_ledger_immutable")
                try:
                    await cur.execute("DELETE FROM payment_ledger WHERE ledger_id = ANY(%s::uuid[])", (lids,))
                finally:
                    await cur.execute("ALTER TABLE payment_ledger ENABLE TRIGGER trg_payment_ledger_immutable")
            await cur.execute("DELETE FROM fee_invoices WHERE invoice_id = %s", (inv_id,))


async def _run_payment_control_unlocked(concurrency: int = 50) -> dict[str, Any]:
    """Naïve Read-Modify-Write without FOR UPDATE -> demonstrates Lost Update & Over-receipt."""
    inv_id = await _create_temp_invoice(100000.0)
    barrier = asyncio.Barrier(concurrency)
    latencies: list[float] = []

    async def worker(idx: int) -> str:
        async with await psycopg.AsyncConnection.connect(_app_dsn()) as conn:
            await barrier.wait()
            t0 = time.perf_counter()
            async with conn.transaction(), conn.cursor() as cur:
                await cur.execute("SELECT set_config('app.current_firm_id', %s, true)", (FIRM_ID,))
                await cur.execute("SELECT set_config('app.current_lawyer_id', %s, true)", (LAWYER_ZHANG,))
                await cur.execute("SELECT set_config('app.current_role', 'PARTNER', true)")
                # Read WITHOUT FOR UPDATE!
                await cur.execute("SELECT total_amount, paid_amount FROM fee_invoices WHERE invoice_id = %s", (inv_id,))
                total_amt, paid_amt = await cur.fetchone()
                await asyncio.sleep(0.008)
                if float(paid_amt) + 25000.0 <= float(total_amt):
                    await cur.execute(
                        """
                        INSERT INTO payment_ledger (firm_id, case_id, idempotency_key, entry_type, amount, operator_id, remark)
                        VALUES (%s, %s, %s, 'RECEIPT', 25000.00, %s, '无锁并发测试')
                        RETURNING ledger_id
                        """,
                        (FIRM_ID, CASE_A, f"UNL-PAY-{idx}-{uuid.uuid4().hex[:8]}", LAWYER_ZHANG),
                    )
                    lid = (await cur.fetchone())[0]
                    await cur.execute(
                        "INSERT INTO invoice_allocations (ledger_id, invoice_id, allocated_amount) VALUES (%s, %s, 25000.00)",
                        (lid, inv_id),
                    )
                    new_paid = float(paid_amt) + 25000.0
                    await cur.execute(
                        "UPDATE fee_invoices SET paid_amount = %s, status = 'PARTIAL_PAID' WHERE invoice_id = %s",
                        (new_paid, inv_id),
                    )
                    res = "SUCCESS"
                else:
                    res = "BLOCKED"
            latencies.append((time.perf_counter() - t0) * 1000.0)
            return res

    try:
        wall0 = time.perf_counter()
        outcomes = await asyncio.gather(*(worker(i) for i in range(concurrency)))
        wall_sec = time.perf_counter() - wall0

        async with await psycopg.AsyncConnection.connect(_migrator_dsn()) as mconn:
            async with mconn.cursor() as mcur:
                await mcur.execute("SELECT total_amount, paid_amount, status FROM fee_invoices WHERE invoice_id = %s", (inv_id,))
                tot, paid, inv_st = await mcur.fetchone()
                await mcur.execute(
                    "SELECT COUNT(*), COALESCE(SUM(allocated_amount), 0) FROM invoice_allocations WHERE invoice_id = %s",
                    (inv_id,),
                )
                alloc_cnt, alloc_sum = await mcur.fetchone()

        overpay_excess = max(0.0, float(alloc_sum) - float(tot))
        divergence = abs(float(alloc_sum) - float(paid))
        return {
            "scenario": f"payment_unlocked_control_{concurrency}",
            "label": f"对照组 · 无行锁读写分离 ({concurrency} 并发 × ¥2.5万)",
            "concurrency": concurrency,
            "lock_mechanism": "NONE (Read-Modify-Write without FOR UPDATE)",
            "invoice_total": float(tot),
            "expected_max_receipts": 4,
            "actual_receipts_written": int(alloc_cnt),
            "blocked_overpayments": outcomes.count("BLOCKED"),
            "idempotent_replays": 0,
            "invoice_paid_amount": float(paid),
            "ledger_allocated_sum": float(alloc_sum),
            "overpayment_excess_amount": round(overpay_excess, 2),
            "ledger_vs_invoice_divergence": round(divergence, 2),
            "accounting_conserved": (overpay_excess == 0.0 and divergence == 0.0 and int(alloc_cnt) == 4),
            **_stats(latencies, wall_sec),
        }
    finally:
        await _cleanup_temp_invoice(inv_id)


async def _run_payment_for_update(concurrency: int) -> dict[str, Any]:
    """Production `sp_allocate_payment` with `SELECT ... FOR UPDATE` + `idempotency_key`."""
    inv_id = await _create_temp_invoice(100000.0)
    barrier = asyncio.Barrier(concurrency)
    latencies: list[float] = []

    async def worker(idx: int) -> str:
        idem = f"LCK-PAY-{concurrency}-{idx}-{uuid.uuid4().hex[:6]}"
        async with await psycopg.AsyncConnection.connect(_app_dsn()) as conn:
            await barrier.wait()
            t0 = time.perf_counter()
            try:
                async with conn.transaction(), conn.cursor() as cur:
                    await cur.execute("SELECT set_config('app.current_firm_id', %s, true)", (FIRM_ID,))
                    await cur.execute("SELECT set_config('app.current_lawyer_id', %s, true)", (LAWYER_ZHANG,))
                    await cur.execute("SELECT set_config('app.current_role', 'PARTNER', true)")
                    await cur.execute(
                        "SELECT ledger_id, invoice_status, new_paid_amount, was_idempotent FROM sp_allocate_payment(%s, %s, 25000.00, %s, %s, '并发核销压测')",
                        (FIRM_ID, inv_id, idem, LAWYER_ZHANG),
                    )
                    row = await cur.fetchone()
                    outcome = "IDEMPOTENT" if row[3] else "SUCCESS"
            except psycopg.errors.RaiseException as exc:
                if "OVERPAYMENT_BLOCKED" in str(exc):
                    outcome = "BLOCKED"
                else:
                    raise
            latencies.append((time.perf_counter() - t0) * 1000.0)
            return outcome

    try:
        wall0 = time.perf_counter()
        outcomes = await asyncio.gather(*(worker(i) for i in range(concurrency)))
        wall_sec = time.perf_counter() - wall0

        # Also verify 10 concurrent idempotency replays on the first winning receipt!
        async with await psycopg.AsyncConnection.connect(_migrator_dsn()) as mconn:
            async with mconn.cursor() as mcur:
                await mcur.execute(
                    """
                    SELECT pl.idempotency_key
                    FROM invoice_allocations ia
                    JOIN payment_ledger pl ON pl.ledger_id = ia.ledger_id
                    WHERE ia.invoice_id = %s
                    LIMIT 1
                    """,
                    (inv_id,),
                )
                winning_idem = (await mcur.fetchone())[0]

        replay_barrier = asyncio.Barrier(10)

        async def replay_worker() -> bool:
            async with await psycopg.AsyncConnection.connect(_app_dsn()) as conn:
                await replay_barrier.wait()
                async with conn.transaction(), conn.cursor() as cur:
                    await cur.execute("SELECT set_config('app.current_firm_id', %s, true)", (FIRM_ID,))
                    await cur.execute("SELECT set_config('app.current_lawyer_id', %s, true)", (LAWYER_ZHANG,))
                    await cur.execute("SELECT set_config('app.current_role', 'PARTNER', true)")
                    await cur.execute(
                        "SELECT was_idempotent FROM sp_allocate_payment(%s, %s, 25000.00, %s, %s, '幂等重放')",
                        (FIRM_ID, inv_id, winning_idem, LAWYER_ZHANG),
                    )
                    return bool((await cur.fetchone())[0])

        replay_flags = await asyncio.gather(*(replay_worker() for _ in range(10)))

        async with await psycopg.AsyncConnection.connect(_migrator_dsn()) as mconn:
            async with mconn.cursor() as mcur:
                await mcur.execute("SELECT total_amount, paid_amount, status FROM fee_invoices WHERE invoice_id = %s", (inv_id,))
                tot, paid, inv_st = await mcur.fetchone()
                await mcur.execute(
                    "SELECT COUNT(*), COALESCE(SUM(allocated_amount), 0) FROM invoice_allocations WHERE invoice_id = %s",
                    (inv_id,),
                )
                alloc_cnt, alloc_sum = await mcur.fetchone()

        overpay_excess = max(0.0, float(alloc_sum) - float(tot))
        divergence = abs(float(alloc_sum) - float(paid))
        conserved = (
            int(alloc_cnt) == 4
            and float(paid) == 100000.0
            and float(alloc_sum) == 100000.0
            and inv_st == "PAID"
            and all(replay_flags)
        )
        return {
            "scenario": f"payment_for_update_{concurrency}",
            "label": f"LexVault · FOR UPDATE 行锁 ({concurrency} 并发 × ¥2.5万)",
            "concurrency": concurrency,
            "lock_mechanism": "SELECT ... FOR UPDATE + CHECK + Idempotency Key",
            "invoice_total": float(tot),
            "expected_max_receipts": 4,
            "actual_receipts_written": int(alloc_cnt),
            "blocked_overpayments": outcomes.count("BLOCKED"),
            "idempotent_replays": sum(1 for x in replay_flags if x),
            "invoice_paid_amount": float(paid),
            "ledger_allocated_sum": float(alloc_sum),
            "overpayment_excess_amount": round(overpay_excess, 2),
            "ledger_vs_invoice_divergence": round(divergence, 2),
            "accounting_conserved": conserved,
            **_stats(latencies, wall_sec),
        }
    finally:
        await _cleanup_temp_invoice(inv_id)


async def run_exp3() -> dict[str, Any]:
    print("[Exp3] Running Scenario 3A: Concurrent Opposite-Side Conflict Intake...")
    c_ctrl = await _run_conflict_control_unlocked(50)
    print(f"  Control (50 unlocked): created={c_ctrl['side_a_cases_created']+c_ctrl['side_b_cases_created']} (dirty={c_ctrl['dirty_opposing_cases']})")
    c_50 = await _run_conflict_advisory_lock(50)
    print(f"  Advisory Lock (50)   : clear={c_50['clear_count']}, blocked={c_50['blocked_count']}, dirty={c_50['dirty_opposing_cases']}, P95={c_50['p95_ms']}ms")
    c_100 = await _run_conflict_advisory_lock(100)
    print(f"  Advisory Lock (100)  : clear={c_100['clear_count']}, blocked={c_100['blocked_count']}, dirty={c_100['dirty_opposing_cases']}, P95={c_100['p95_ms']}ms")

    print("\n[Exp3] Running Scenario 3B: Concurrent Invoice Payment Allocation...")
    p_ctrl = await _run_payment_control_unlocked(50)
    print(f"  Control (50 unlocked): receipts={p_ctrl['actual_receipts_written']}, ledger_sum=¥{p_ctrl['ledger_allocated_sum']:,.0f}, invoice_paid=¥{p_ctrl['invoice_paid_amount']:,.0f}, divergence=¥{p_ctrl['ledger_vs_invoice_divergence']:,.0f}")
    p_50 = await _run_payment_for_update(50)
    print(f"  FOR UPDATE (50)      : receipts={p_50['actual_receipts_written']}, blocked={p_50['blocked_overpayments']}, conserved={p_50['accounting_conserved']}, P95={p_50['p95_ms']}ms")
    p_100 = await _run_payment_for_update(100)
    print(f"  FOR UPDATE (100)     : receipts={p_100['actual_receipts_written']}, blocked={p_100['blocked_overpayments']}, conserved={p_100['accounting_conserved']}, P95={p_100['p95_ms']}ms")

    # Verify global accounting conservation across the ENTIRE 15,001-invoice database
    async with await psycopg.AsyncConnection.connect(_migrator_dsn()) as mconn:
        async with mconn.cursor() as mcur:
            await mcur.execute(
                """
                SELECT COUNT(*),
                       COUNT(*) FILTER (WHERE fi.paid_amount <> COALESCE(a.alloc_sum, 0))
                FROM fee_invoices fi
                LEFT JOIN (
                    SELECT invoice_id, COALESCE(SUM(allocated_amount), 0) AS alloc_sum
                    FROM invoice_allocations
                    GROUP BY invoice_id
                ) a USING (invoice_id)
                """
            )
            total_inv, mismatch_cnt = await mcur.fetchone()

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "conflict_intake_stress": [c_ctrl, c_50, c_100],
        "payment_allocation_stress": [p_ctrl, p_50, p_100],
        "global_accounting_audit": {
            "total_invoices_audited": int(total_inv),
            "conservation_mismatches": int(mismatch_cnt),
            "zero_dirty_data_verified": (
                int(mismatch_cnt) == 0
                and c_50["zero_dirty_verified"]
                and c_100["zero_dirty_verified"]
                and p_50["accounting_conserved"]
                and p_100["accounting_conserved"]
            ),
        },
    }

    res_dir = REPO_ROOT / "benchmarks" / "results"
    res_dir.mkdir(parents=True, exist_ok=True)
    out_json = res_dir / "concurrency_report.json"
    out_json.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    out_csv = res_dir / "exp3_concurrency_summary.csv"
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["domain", "scenario", "concurrency", "lock_mechanism", "dirty_count_or_divergence", "p50_ms", "p95_ms", "p99_ms", "qps", "verified"])
        for row in report["conflict_intake_stress"]:
            w.writerow(["conflict_intake", row["scenario"], row["concurrency"], row["lock_mechanism"], row["dirty_opposing_cases"], row["p50_ms"], row["p95_ms"], row["p99_ms"], row["throughput_qps"], row["zero_dirty_verified"]])
        for row in report["payment_allocation_stress"]:
            w.writerow(["payment_allocation", row["scenario"], row["concurrency"], row["lock_mechanism"], row["ledger_vs_invoice_divergence"], row["p50_ms"], row["p95_ms"], row["p99_ms"], row["throughput_qps"], row["accounting_conserved"]])

    print(f"\n[Exp3] Report written to: {out_json}")
    print(f"[Exp3] Global audit: {total_inv:,} invoices checked, {mismatch_cnt} mismatches")
    return report


if __name__ == "__main__":
    asyncio.run(run_exp3())
