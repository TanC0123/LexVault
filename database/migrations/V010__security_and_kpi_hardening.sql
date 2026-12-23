-- ==============================================================================
-- V010: Database Kernel Security, RLS Privilege Hardening & KPI Correctness
--
-- Fixes:
--   1. Closes RLS privilege escalation on `case_members` (prevents unauthorized
--      associates / risk officers from self-enrolling into confidential cases).
--   2. Tightens `time_entries` RLS so non-member Partners/Admins cannot read or
--      insert time entries belonging to confidential cases.
--   3. Enforces fail-closed RLS context check inside SECURITY DEFINER
--      `sp_check_and_create_case_conflict_safe()`, handles NULL opponent lock
--      key safely, and enforces `valid_from <= CURRENT_DATE` on equity edges.
--   4. Enforces `cases` Chinese Wall visibility & tenant-scoped idempotency
--      inside `sp_allocate_payment()` and `sp_reverse_payment()`, plus VOID /
--      negative balance guards.
--   5. Fixes silent ~33x understatement bug in `mv_firm_kpi_summary` caused by
--      `SUM(DISTINCT ba.contract_amount)` collapsing equal contract amounts.
--   6. Fixes dead row-count placeholder in `sp_reset_demo_sandbox()`.
-- ==============================================================================

-- ------------------------------------------------------------------------------
-- 1. Non-recursive SECURITY DEFINER helpers for strict Chinese Wall policies
-- ------------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION app_can_manage_case_members(p_case_id UUID)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT app_current_firm_id() IS NOT NULL
       AND app_current_lawyer_id() IS NOT NULL
       AND EXISTS (
           SELECT 1
           FROM cases c
           WHERE c.case_id = p_case_id
             AND c.firm_id = app_current_firm_id()
             AND (
                 c.lead_lawyer_id = app_current_lawyer_id()
                 OR (app_current_role() = 'ADMIN' AND NOT c.is_confidential)
                 OR (
                     app_current_role() IN ('ADMIN', 'PARTNER')
                     AND EXISTS (
                         SELECT 1
                         FROM case_members cm
                         WHERE cm.case_id = c.case_id
                           AND cm.firm_id = c.firm_id
                           AND cm.lawyer_id = app_current_lawyer_id()
                     )
                 )
             )
       );
$$;

CREATE OR REPLACE FUNCTION app_is_case_non_confidential(p_case_id UUID)
RETURNS BOOLEAN
LANGUAGE sql
STABLE
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
    SELECT app_current_firm_id() IS NOT NULL
       AND EXISTS (
           SELECT 1
           FROM cases c
           WHERE c.case_id = p_case_id
             AND c.firm_id = app_current_firm_id()
             AND NOT c.is_confidential
       );
$$;

GRANT EXECUTE ON FUNCTION app_can_manage_case_members(UUID) TO lexvault_app;
GRANT EXECUTE ON FUNCTION app_is_case_non_confidential(UUID) TO lexvault_app;

-- Replace overly permissive `rls_case_members_write` with strict per-command policies
DROP POLICY IF EXISTS rls_case_members_write ON case_members;
DROP POLICY IF EXISTS rls_case_members_insert ON case_members;
DROP POLICY IF EXISTS rls_case_members_update ON case_members;
DROP POLICY IF EXISTS rls_case_members_delete ON case_members;

CREATE POLICY rls_case_members_insert ON case_members
FOR INSERT
WITH CHECK (
    firm_id = app_current_firm_id()
    AND app_can_manage_case_members(case_id)
);

CREATE POLICY rls_case_members_update ON case_members
FOR UPDATE
USING (
    firm_id = app_current_firm_id()
    AND app_can_manage_case_members(case_id)
)
WITH CHECK (
    firm_id = app_current_firm_id()
    AND app_can_manage_case_members(case_id)
);

CREATE POLICY rls_case_members_delete ON case_members
FOR DELETE
USING (
    firm_id = app_current_firm_id()
    AND app_can_manage_case_members(case_id)
);

-- ------------------------------------------------------------------------------
-- 2. Tighten `time_entries` RLS against non-member confidential access
-- ------------------------------------------------------------------------------
DROP POLICY IF EXISTS rls_time_entries_wall ON time_entries;

CREATE POLICY rls_time_entries_wall ON time_entries
FOR ALL
USING (
    firm_id = app_current_firm_id()
    AND (
        lawyer_id = app_current_lawyer_id()
        OR EXISTS (
            SELECT 1
            FROM case_members cm
            WHERE cm.case_id = time_entries.case_id
              AND cm.firm_id = app_current_firm_id()
              AND cm.lawyer_id = app_current_lawyer_id()
        )
        OR (
            app_current_role() IN ('PARTNER', 'ADMIN')
            AND app_is_case_non_confidential(case_id)
        )
    )
)
WITH CHECK (
    firm_id = app_current_firm_id()
    AND EXISTS (
        SELECT 1
        FROM case_members cm
        WHERE cm.case_id = time_entries.case_id
          AND cm.firm_id = app_current_firm_id()
          AND cm.lawyer_id = app_current_lawyer_id()
    )
);

-- ------------------------------------------------------------------------------
-- 3. Harden `sp_check_and_create_case_conflict_safe()` (Fail-Closed + valid_from)
-- ------------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION sp_check_and_create_case_conflict_safe(
    p_firm_id            UUID,
    p_applicant_lawyer   UUID,
    p_case_no            VARCHAR,
    p_title              VARCHAR,
    p_case_type          VARCHAR,
    p_client_entity_id   UUID,
    p_opponent_entity_id UUID,
    p_is_confidential    BOOLEAN DEFAULT false
)
RETURNS TABLE (
    check_id        UUID,
    result_status   VARCHAR,
    created_case_id UUID,
    conflict_paths  JSONB
)
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_lock_key       BIGINT;
    v_conflicts      JSONB;
    v_check_id       UUID;
    v_new_case_id    UUID := NULL;
    v_ctx_firm       UUID;
    v_ctx_lawyer     UUID;
    v_opp_key        TEXT;
BEGIN
    -- Fail-Closed context enforcement for runtime app role `lexvault_app`
    v_ctx_firm := app_current_firm_id();
    v_ctx_lawyer := app_current_lawyer_id();
    IF session_user = 'lexvault_app' AND (v_ctx_firm IS NULL OR v_ctx_lawyer IS NULL) THEN
        RAISE EXCEPTION 'SECURITY_VIOLATION: Transaction-scoped RLS context (SET LOCAL) is required.'
            USING ERRCODE = '42501';
    END IF;
    IF v_ctx_firm IS NOT NULL AND v_ctx_firm <> p_firm_id THEN
        RAISE EXCEPTION 'SECURITY_VIOLATION: Firm context mismatch.' USING ERRCODE = '42501';
    END IF;
    IF v_ctx_lawyer IS NOT NULL AND v_ctx_lawyer <> p_applicant_lawyer THEN
        RAISE EXCEPTION 'SECURITY_VIOLATION: Lawyer context mismatch.' USING ERRCODE = '42501';
    END IF;

    -- Canonical pair advisory transaction lock (NULL-safe if opponent is omitted)
    v_opp_key := COALESCE(p_opponent_entity_id::text, 'NONE');
    v_lock_key := hashtextextended(
        p_firm_id::text || ':' ||
        LEAST(p_client_entity_id::text, v_opp_key) || ':' ||
        GREATEST(p_client_entity_id::text, v_opp_key),
        0
    );
    PERFORM pg_advisory_xact_lock(v_lock_key);

    -- Bidirectional 3-hop equity/affiliate traversal with cycle & validity window protection
    WITH RECURSIVE opp_graph(entity_id, depth, path_ids, path_names) AS (
        SELECT
            c.entity_id,
            0,
            ARRAY[c.entity_id],
            ARRAY[c.legal_name::text]
        FROM clients c
        WHERE p_opponent_entity_id IS NOT NULL
          AND c.entity_id = p_opponent_entity_id
          AND c.firm_id = p_firm_id

        UNION ALL

        SELECT
            next_ent.entity_id,
            og.depth + 1,
            og.path_ids || next_ent.entity_id,
            og.path_names || (rel.relation_type || ' -> ' || next_ent.legal_name)::text
        FROM opp_graph og
        JOIN entity_relations rel
          ON rel.firm_id = p_firm_id
         AND (rel.valid_from IS NULL OR rel.valid_from <= CURRENT_DATE)
         AND (rel.valid_to IS NULL OR rel.valid_to >= CURRENT_DATE)
         AND (rel.from_entity_id = og.entity_id OR rel.to_entity_id = og.entity_id)
        JOIN clients next_ent
          ON next_ent.entity_id = CASE
                WHEN rel.from_entity_id = og.entity_id THEN rel.to_entity_id
                ELSE rel.from_entity_id
             END
        WHERE og.depth < 3
          AND NOT (next_ent.entity_id = ANY(og.path_ids))
    ),
    client_graph(entity_id, depth, path_ids, path_names) AS (
        SELECT
            c.entity_id,
            0,
            ARRAY[c.entity_id],
            ARRAY[c.legal_name::text]
        FROM clients c
        WHERE c.entity_id = p_client_entity_id
          AND c.firm_id = p_firm_id

        UNION ALL

        SELECT
            next_ent.entity_id,
            cg.depth + 1,
            cg.path_ids || next_ent.entity_id,
            cg.path_names || (rel.relation_type || ' -> ' || next_ent.legal_name)::text
        FROM client_graph cg
        JOIN entity_relations rel
          ON rel.firm_id = p_firm_id
         AND (rel.valid_from IS NULL OR rel.valid_from <= CURRENT_DATE)
         AND (rel.valid_to IS NULL OR rel.valid_to >= CURRENT_DATE)
         AND (rel.from_entity_id = cg.entity_id OR rel.to_entity_id = cg.entity_id)
        JOIN clients next_ent
          ON next_ent.entity_id = CASE
                WHEN rel.from_entity_id = cg.entity_id THEN rel.to_entity_id
                ELSE rel.from_entity_id
             END
        WHERE cg.depth < 3
          AND NOT (next_ent.entity_id = ANY(cg.path_ids))
    ),
    hits AS (
        SELECT
            cs.case_id,
            cs.case_no,
            CASE WHEN cs.is_confidential THEN '[绝密案件-按保密墙脱敏]' ELSE cs.title END AS safe_title,
            'OPPONENT_IS_EXISTING_CLIENT'::TEXT AS conflict_reason,
            og.depth,
            og.path_names
        FROM cases cs
        JOIN opp_graph og ON cs.client_entity_id = og.entity_id
        WHERE cs.firm_id = p_firm_id
          AND cs.status IN ('DRAFT', 'ACTIVE')

        UNION ALL

        SELECT
            cs.case_id,
            cs.case_no,
            CASE WHEN cs.is_confidential THEN '[绝密案件-按保密墙脱敏]' ELSE cs.title END AS safe_title,
            'CLIENT_IS_EXISTING_OPPONENT'::TEXT AS conflict_reason,
            cg.depth,
            cg.path_names
        FROM cases cs
        JOIN client_graph cg ON cs.opponent_entity_id = cg.entity_id
        WHERE cs.firm_id = p_firm_id
          AND cs.status IN ('DRAFT', 'ACTIVE')
    )
    SELECT COALESCE(
        jsonb_agg(
            jsonb_build_object(
                'conflict_case_no', case_no,
                'case_title', safe_title,
                'reason', conflict_reason,
                'hop_depth', depth,
                'relation_path', path_names
            )
        ),
        '[]'::jsonb
    )
    INTO v_conflicts
    FROM hits;

    IF jsonb_array_length(v_conflicts) > 0 THEN
        INSERT INTO conflict_checks (
            firm_id, case_id, applicant_lawyer_id,
            client_entity_id, opponent_entity_id,
            result_status, hit_paths_json
        ) VALUES (
            p_firm_id, NULL, p_applicant_lawyer,
            p_client_entity_id, p_opponent_entity_id,
            'CONFLICT_BLOCKED', v_conflicts
        )
        RETURNING conflict_checks.check_id INTO v_check_id;

        RETURN QUERY SELECT v_check_id, 'CONFLICT_BLOCKED'::VARCHAR, NULL::UUID, v_conflicts;
        RETURN;
    END IF;

    INSERT INTO cases (
        firm_id, case_no, title, case_type,
        client_entity_id, opponent_entity_id,
        lead_lawyer_id, is_confidential, status
    ) VALUES (
        p_firm_id, p_case_no, p_title, p_case_type,
        p_client_entity_id, p_opponent_entity_id,
        p_applicant_lawyer, p_is_confidential, 'ACTIVE'
    )
    RETURNING cases.case_id INTO v_new_case_id;

    INSERT INTO case_members (case_id, lawyer_id, firm_id, member_role, can_view_finance)
    VALUES (v_new_case_id, p_applicant_lawyer, p_firm_id, 'LEAD', true);

    INSERT INTO conflict_checks (
        firm_id, case_id, applicant_lawyer_id,
        client_entity_id, opponent_entity_id,
        result_status, hit_paths_json
    ) VALUES (
        p_firm_id, v_new_case_id, p_applicant_lawyer,
        p_client_entity_id, p_opponent_entity_id,
        'CLEAR', '[]'::jsonb
    )
    RETURNING conflict_checks.check_id INTO v_check_id;

    RETURN QUERY SELECT v_check_id, 'CLEAR'::VARCHAR, v_new_case_id, '[]'::jsonb;
END;
$$;

GRANT EXECUTE ON FUNCTION sp_check_and_create_case_conflict_safe(UUID, UUID, VARCHAR, VARCHAR, VARCHAR, UUID, UUID, BOOLEAN) TO lexvault_app;

-- ------------------------------------------------------------------------------
-- 4. Harden `sp_allocate_payment()` & `sp_reverse_payment()` with RLS Case Check
-- ------------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION sp_allocate_payment(
    p_firm_id         UUID,
    p_invoice_id      UUID,
    p_amount          NUMERIC(14, 2),
    p_idempotency_key VARCHAR,
    p_operator_id     UUID,
    p_remark          TEXT DEFAULT NULL
)
RETURNS TABLE (
    ledger_id       UUID,
    invoice_status  VARCHAR,
    new_paid_amount NUMERIC(14, 2),
    was_idempotent  BOOLEAN
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_ctx_firm        UUID;
    v_ctx_lawyer      UUID;
    v_existing_ledger UUID;
    v_invoice         RECORD;
    v_new_ledger_id   UUID;
    v_updated_paid    NUMERIC(14, 2);
    v_new_status      VARCHAR(20);
BEGIN
    v_ctx_firm := app_current_firm_id();
    v_ctx_lawyer := app_current_lawyer_id();
    IF session_user = 'lexvault_app' AND (v_ctx_firm IS NULL OR v_ctx_lawyer IS NULL) THEN
        RAISE EXCEPTION 'SECURITY_VIOLATION: Transaction-scoped RLS context (SET LOCAL) is required.'
            USING ERRCODE = '42501';
    END IF;
    IF v_ctx_firm IS NOT NULL AND v_ctx_firm <> p_firm_id THEN
        RAISE EXCEPTION 'SECURITY_VIOLATION: Firm context mismatch.' USING ERRCODE = '42501';
    END IF;
    IF v_ctx_lawyer IS NOT NULL AND v_ctx_lawyer <> p_operator_id THEN
        RAISE EXCEPTION 'SECURITY_VIOLATION: Operator context mismatch.' USING ERRCODE = '42501';
    END IF;

    IF p_amount IS NULL OR p_amount <= 0 THEN
        RAISE EXCEPTION 'INVALID_AMOUNT: Payment amount must be positive.' USING ERRCODE = '22023';
    END IF;

    -- Row-level exclusive lock on target invoice FIRST so concurrent idempotency & overpayment serialize cleanly
    SELECT fi.invoice_id, fi.firm_id, fi.case_id, fi.total_amount, fi.paid_amount, fi.status
    INTO v_invoice
    FROM fee_invoices fi
    WHERE fi.invoice_id = p_invoice_id
      AND fi.firm_id = p_firm_id
    FOR UPDATE;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'INVOICE_NOT_FOUND: Invoice % does not exist in firm %.', p_invoice_id, p_firm_id
            USING ERRCODE = 'P0002';
    END IF;

    -- SECURITY INVOKER query against RLS-protected `cases` enforces Chinese Wall
    IF NOT EXISTS (SELECT 1 FROM cases c WHERE c.case_id = v_invoice.case_id) THEN
        RAISE EXCEPTION 'CASE_ACCESS_DENIED: Invoice belongs to a case hidden by PostgreSQL RLS Chinese Wall.'
            USING ERRCODE = '42501';
    END IF;

    -- Tenant-scoped idempotency check (after row lock -> concurrent same-key retries return cleanly)
    SELECT pl.ledger_id INTO v_existing_ledger
    FROM payment_ledger pl
    WHERE pl.firm_id = p_firm_id
      AND pl.idempotency_key = p_idempotency_key;

    IF v_existing_ledger IS NOT NULL THEN
        RETURN QUERY SELECT v_existing_ledger, v_invoice.status, v_invoice.paid_amount, true;
        RETURN;
    END IF;

    IF v_invoice.status = 'VOID' THEN
        RAISE EXCEPTION 'INVOICE_VOID: Cannot allocate payment to a VOID invoice.'
            USING ERRCODE = 'P0001';
    END IF;

    IF v_invoice.paid_amount + p_amount > v_invoice.total_amount THEN
        RAISE EXCEPTION 'OVERPAYMENT_BLOCKED: Remaining balance is %, attempted %.',
            (v_invoice.total_amount - v_invoice.paid_amount), p_amount
            USING ERRCODE = 'P0001';
    END IF;

    INSERT INTO payment_ledger (
        firm_id, case_id, idempotency_key,
        entry_type, amount, ref_ledger_id,
        remark, operator_id
    ) VALUES (
        p_firm_id, v_invoice.case_id, p_idempotency_key,
        'RECEIPT', p_amount, NULL,
        p_remark, p_operator_id
    )
    RETURNING payment_ledger.ledger_id INTO v_new_ledger_id;

    INSERT INTO invoice_allocations (ledger_id, invoice_id, allocated_amount)
    VALUES (v_new_ledger_id, p_invoice_id, p_amount);

    v_updated_paid := v_invoice.paid_amount + p_amount;
    v_new_status := CASE
        WHEN v_updated_paid = v_invoice.total_amount THEN 'PAID'
        ELSE 'PARTIAL_PAID'
    END;

    UPDATE fee_invoices
    SET paid_amount = v_updated_paid,
        status      = v_new_status
    WHERE invoice_id = p_invoice_id;

    RETURN QUERY SELECT v_new_ledger_id, v_new_status, v_updated_paid, false;
END;
$$;

CREATE OR REPLACE FUNCTION sp_reverse_payment(
    p_firm_id         UUID,
    p_orig_ledger_id  UUID,
    p_idempotency_key VARCHAR,
    p_operator_id     UUID,
    p_reason          TEXT
)
RETURNS TABLE (
    reversal_ledger_id UUID,
    invoice_id         UUID,
    invoice_status     VARCHAR,
    new_paid_amount    NUMERIC(14, 2)
)
LANGUAGE plpgsql
AS $$
DECLARE
    v_ctx_firm     UUID;
    v_ctx_lawyer   UUID;
    v_orig         RECORD;
    v_alloc        RECORD;
    v_invoice      RECORD;
    v_rev_id       UUID;
    v_updated_paid NUMERIC(14, 2);
    v_new_status   VARCHAR(20);
BEGIN
    v_ctx_firm := app_current_firm_id();
    v_ctx_lawyer := app_current_lawyer_id();
    IF session_user = 'lexvault_app' AND (v_ctx_firm IS NULL OR v_ctx_lawyer IS NULL) THEN
        RAISE EXCEPTION 'SECURITY_VIOLATION: Transaction-scoped RLS context (SET LOCAL) is required.'
            USING ERRCODE = '42501';
    END IF;
    IF v_ctx_firm IS NOT NULL AND v_ctx_firm <> p_firm_id THEN
        RAISE EXCEPTION 'SECURITY_VIOLATION: Firm context mismatch.' USING ERRCODE = '42501';
    END IF;
    IF v_ctx_lawyer IS NOT NULL AND v_ctx_lawyer <> p_operator_id THEN
        RAISE EXCEPTION 'SECURITY_VIOLATION: Operator context mismatch.' USING ERRCODE = '42501';
    END IF;

    SELECT pl.ledger_id, pl.firm_id, pl.case_id, pl.entry_type, pl.amount
    INTO v_orig
    FROM payment_ledger pl
    WHERE pl.ledger_id = p_orig_ledger_id
      AND pl.firm_id = p_firm_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'LEDGER_NOT_FOUND: Original ledger % not found.', p_orig_ledger_id USING ERRCODE = 'P0002';
    END IF;

    IF NOT EXISTS (SELECT 1 FROM cases c WHERE c.case_id = v_orig.case_id) THEN
        RAISE EXCEPTION 'CASE_ACCESS_DENIED: Ledger belongs to a case hidden by PostgreSQL RLS Chinese Wall.'
            USING ERRCODE = '42501';
    END IF;

    IF v_orig.entry_type <> 'RECEIPT' THEN
        RAISE EXCEPTION 'INVALID_REVERSAL: Only RECEIPT entries can be reversed.' USING ERRCODE = 'P0001';
    END IF;

    SELECT ia.invoice_id, ia.allocated_amount
    INTO v_alloc
    FROM invoice_allocations ia
    WHERE ia.ledger_id = p_orig_ledger_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'ALLOCATION_NOT_FOUND: Allocation missing for ledger %.', p_orig_ledger_id USING ERRCODE = 'P0002';
    END IF;

    SELECT fi.invoice_id, fi.total_amount, fi.paid_amount, fi.status
    INTO v_invoice
    FROM fee_invoices fi
    WHERE fi.invoice_id = v_alloc.invoice_id
    FOR UPDATE;

    IF v_invoice.status = 'VOID' THEN
        RAISE EXCEPTION 'INVOICE_VOID: Cannot reverse payment on a VOID invoice.' USING ERRCODE = 'P0001';
    END IF;

    -- Insert negative red-ink reversal FIRST so partial unique index (`uq_payment_ledger_single_reversal`)
    -- raises UniqueViolation (23505) on duplicate reversal attempts before balance checks.
    INSERT INTO payment_ledger (
        firm_id, case_id, idempotency_key,
        entry_type, amount, ref_ledger_id,
        remark, operator_id
    ) VALUES (
        p_firm_id, v_orig.case_id, p_idempotency_key,
        'REVERSAL_RED_INK', -v_orig.amount, p_orig_ledger_id,
        p_reason, p_operator_id
    )
    RETURNING payment_ledger.ledger_id INTO v_rev_id;

    v_updated_paid := v_invoice.paid_amount - v_alloc.allocated_amount;
    IF v_updated_paid < 0 THEN
        RAISE EXCEPTION 'BALANCE_UNDERFLOW: Reversal would result in negative paid_amount (%).', v_updated_paid
            USING ERRCODE = 'P0001';
    END IF;

    INSERT INTO invoice_allocations (ledger_id, invoice_id, allocated_amount)
    VALUES (v_rev_id, v_alloc.invoice_id, -v_alloc.allocated_amount);

    v_new_status := CASE
        WHEN v_updated_paid = 0 THEN 'ISSUED'
        WHEN v_updated_paid < v_invoice.total_amount THEN 'PARTIAL_PAID'
        ELSE 'PAID'
    END;

    UPDATE fee_invoices
    SET paid_amount = v_updated_paid,
        status      = v_new_status
    WHERE fee_invoices.invoice_id = v_alloc.invoice_id;

    RETURN QUERY SELECT v_rev_id, v_alloc.invoice_id, v_new_status, v_updated_paid;
END;
$$;

GRANT EXECUTE ON FUNCTION sp_allocate_payment(UUID, UUID, NUMERIC, VARCHAR, UUID, TEXT) TO lexvault_app;
GRANT EXECUTE ON FUNCTION sp_reverse_payment(UUID, UUID, VARCHAR, UUID, TEXT) TO lexvault_app;

-- ------------------------------------------------------------------------------
-- 5. Fix `mv_firm_kpi_summary` SUM(DISTINCT) 33x Contract Understatement Bug
-- ------------------------------------------------------------------------------
DROP MATERIALIZED VIEW IF EXISTS mv_firm_kpi_summary;

CREATE MATERIALIZED VIEW mv_firm_kpi_summary AS
SELECT
    l.firm_id,
    l.lawyer_id,
    l.full_name                                                            AS lawyer_name,
    l.department,
    COUNT(DISTINCT c.case_id)                                              AS total_cases,
    COALESCE(ba_agg.total_contract, 0)::NUMERIC(14, 2)                     AS total_contract_amount,
    COALESCE(inv.total_invoiced, 0)::NUMERIC(14, 2)                        AS total_invoiced_amount,
    COALESCE(inv.total_paid, 0)::NUMERIC(14, 2)                            AS total_paid_amount,
    CASE
        WHEN COALESCE(inv.total_invoiced, 0) > 0
        THEN ROUND((COALESCE(inv.total_paid, 0) / inv.total_invoiced) * 100, 2)
        ELSE 0.00
    END                                                                    AS collection_rate_pct,
    COALESCE(te.total_billable_hours, 0)::NUMERIC(10, 2)                   AS total_billable_hours,
    COALESCE(te.total_billable_value, 0)::NUMERIC(14, 2)                   AS total_billable_value,
    COALESCE(ai.total_ai_calls, 0)                                         AS total_ai_calls,
    COALESCE(ai.cache_hits, 0)                                             AS ai_cache_hits,
    COALESCE(ai.total_tokens, 0)                                           AS ai_total_tokens
FROM lawyers l
LEFT JOIN cases c
    ON c.lead_lawyer_id = l.lawyer_id
LEFT JOIN (
    SELECT
        c3.lead_lawyer_id,
        SUM(ba.contract_amount) AS total_contract
    FROM billing_agreements ba
    JOIN cases c3 ON c3.case_id = ba.case_id
    GROUP BY c3.lead_lawyer_id
) ba_agg ON ba_agg.lead_lawyer_id = l.lawyer_id
LEFT JOIN (
    SELECT
        c2.lead_lawyer_id,
        SUM(fi.total_amount) FILTER (WHERE fi.status <> 'VOID') AS total_invoiced,
        SUM(fi.paid_amount)  FILTER (WHERE fi.status <> 'VOID') AS total_paid
    FROM fee_invoices fi
    JOIN cases c2 ON c2.case_id = fi.case_id
    GROUP BY c2.lead_lawyer_id
) inv ON inv.lead_lawyer_id = l.lawyer_id
LEFT JOIN (
    SELECT
        lawyer_id,
        SUM(billable_hours)                         AS total_billable_hours,
        SUM(billable_hours * rate_snapshot)         AS total_billable_value
    FROM time_entries
    WHERE approval_status IN ('APPROVED', 'BILLED')
    GROUP BY lawyer_id
) te ON te.lawyer_id = l.lawyer_id
LEFT JOIN (
    SELECT
        lawyer_id,
        COUNT(*)                                    AS total_ai_calls,
        COUNT(*) FILTER (WHERE cache_hit)           AS cache_hits,
        SUM(token_in + token_out)                   AS total_tokens
    FROM audit_trace_logs
    WHERE event_category = 'AI_RAG_TRACE'
    GROUP BY lawyer_id
) ai ON ai.lawyer_id = l.lawyer_id
GROUP BY
    l.firm_id, l.lawyer_id, l.full_name, l.department,
    ba_agg.total_contract,
    inv.total_invoiced, inv.total_paid,
    te.total_billable_hours, te.total_billable_value,
    ai.total_ai_calls, ai.cache_hits, ai.total_tokens;

CREATE UNIQUE INDEX uq_mv_firm_kpi_summary ON mv_firm_kpi_summary (firm_id, lawyer_id);
GRANT SELECT ON mv_firm_kpi_summary TO lexvault_app;

COMMENT ON MATERIALIZED VIEW mv_firm_kpi_summary IS '律所合伙人创收/回款/工时/AI 成本聚合看板（V010 修正合同总额预聚合，支持 CONCURRENTLY 无锁刷新）';

-- ------------------------------------------------------------------------------
-- 6. Clean up dead row-count placeholder in `sp_reset_demo_sandbox()`
-- ------------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION sp_reset_demo_sandbox()
RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_removed_cases     INT := 0;
    v_removed_ledger    INT := 0;
    v_removed_receipts  INT := 0;
    v_removed_proposals INT := 0;
    v_removed_checks    INT := 0;
    v_start_ts          TIMESTAMPTZ := clock_timestamp();
BEGIN
    DELETE FROM invoice_allocations
    WHERE allocation_id::text NOT LIKE 'a000000%';

    ALTER TABLE payment_ledger DISABLE TRIGGER trg_payment_ledger_immutable;

    DELETE FROM payment_ledger
    WHERE ledger_id::text NOT LIKE 'a000000%'
      AND entry_type = 'REVERSAL_RED_INK';
    GET DIAGNOSTICS v_removed_ledger = ROW_COUNT;

    DELETE FROM payment_ledger
    WHERE ledger_id::text NOT LIKE 'a000000%';
    GET DIAGNOSTICS v_removed_receipts = ROW_COUNT;
    v_removed_ledger := v_removed_ledger + v_removed_receipts;

    ALTER TABLE payment_ledger ENABLE TRIGGER trg_payment_ledger_immutable;

    DELETE FROM fee_invoices
    WHERE invoice_id::text NOT LIKE 'a000000%'
      AND invoice_id <> '88888888-8888-8888-8888-888888888801'::uuid;

    UPDATE fee_invoices
    SET paid_amount = 0.00,
        status      = 'ISSUED'
    WHERE invoice_id = '88888888-8888-8888-8888-888888888801'::uuid;

    DELETE FROM billing_agreements
    WHERE agreement_id::text NOT LIKE 'a000000%'
      AND agreement_id <> '77777777-7777-7777-7777-777777777701'::uuid;

    DELETE FROM time_entries
    WHERE entry_id::text NOT LIKE 'a000000%'
      AND entry_id <> '99999999-9999-9999-9999-999999999901'::uuid;

    UPDATE time_entries
    SET approval_status = 'APPROVED'
    WHERE entry_id = '99999999-9999-9999-9999-999999999901'::uuid;

    DELETE FROM ai_action_proposals;
    GET DIAGNOSTICS v_removed_proposals = ROW_COUNT;

    DELETE FROM ai_agent_checkpoints;

    DELETE FROM case_milestones
    WHERE case_id::text NOT LIKE 'a000000%';

    DELETE FROM outbox_events;

    DELETE FROM document_chunks
    WHERE chunk_id::text NOT LIKE 'a000000%'
      AND chunk_id NOT IN (
          '57777777-7777-7777-7777-777777777701'::uuid,
          '57777777-7777-7777-7777-777777777702'::uuid
      );

    UPDATE document_chunks
    SET is_latest_version = true
    WHERE chunk_id IN (
        '57777777-7777-7777-7777-777777777701'::uuid,
        '57777777-7777-7777-7777-777777777702'::uuid
    );

    DELETE FROM document_versions
    WHERE version_id::text NOT LIKE 'a000000%'
      AND version_id NOT IN (
          '56666666-6666-6666-6666-666666666601'::uuid,
          '56666666-6666-6666-6666-666666666602'::uuid
      );

    DELETE FROM documents
    WHERE doc_id::text NOT LIKE 'a000000%'
      AND doc_id NOT IN (
          '55555555-5555-5555-5555-555555555501'::uuid,
          '55555555-5555-5555-5555-555555555502'::uuid
      );

    UPDATE documents
    SET current_version_no = 1
    WHERE doc_id IN (
        '55555555-5555-5555-5555-555555555501'::uuid,
        '55555555-5555-5555-5555-555555555502'::uuid
    );

    DELETE FROM conflict_checks;
    GET DIAGNOSTICS v_removed_checks = ROW_COUNT;

    DELETE FROM case_members
    WHERE case_id::text NOT LIKE 'a000000%';

    DELETE FROM cases
    WHERE case_id::text NOT LIKE 'a000000%'
      AND case_id NOT IN (
          '44444444-4444-4444-4444-444444444401'::uuid,
          '44444444-4444-4444-4444-444444444402'::uuid
      );
    GET DIAGNOSTICS v_removed_cases = ROW_COUNT;

    UPDATE cases
    SET status = 'ACTIVE'
    WHERE case_id IN (
        '44444444-4444-4444-4444-444444444401'::uuid,
        '44444444-4444-4444-4444-444444444402'::uuid
    );

    INSERT INTO case_members (case_id, lawyer_id, firm_id, member_role, can_view_finance) VALUES
    ('44444444-4444-4444-4444-444444444401', '22222222-2222-2222-2222-222222222201', '11111111-1111-1111-1111-111111111111', 'LEAD',       true),
    ('44444444-4444-4444-4444-444444444401', '22222222-2222-2222-2222-222222222202', '11111111-1111-1111-1111-111111111111', 'CO_COUNSEL', false),
    ('44444444-4444-4444-4444-444444444402', '22222222-2222-2222-2222-222222222201', '11111111-1111-1111-1111-111111111111', 'LEAD',       true)
    ON CONFLICT (case_id, lawyer_id) DO NOTHING;

    DELETE FROM entity_relations
    WHERE relation_id::text NOT LIKE 'a000000%'
      AND relation_id NOT IN (
          '34444444-4444-4444-4444-444444444401'::uuid,
          '34444444-4444-4444-4444-444444444402'::uuid,
          '34444444-4444-4444-4444-444444444403'::uuid
      );

    INSERT INTO entity_relations (relation_id, firm_id, from_entity_id, to_entity_id, relation_type, equity_ratio) VALUES
    ('34444444-4444-4444-4444-444444444401', '11111111-1111-1111-1111-111111111111', '33333333-3333-3333-3333-333333333301', '33333333-3333-3333-3333-333333333302', 'PARENT_SUBSIDIARY', 85.00),
    ('34444444-4444-4444-4444-444444444402', '11111111-1111-1111-1111-111111111111', '33333333-3333-3333-3333-333333333306', '33333333-3333-3333-3333-333333333307', 'AFFILIATE',         30.00),
    ('34444444-4444-4444-4444-444444444403', '11111111-1111-1111-1111-111111111111', '33333333-3333-3333-3333-333333333307', '33333333-3333-3333-3333-333333333306', 'AFFILIATE',         25.00)
    ON CONFLICT (relation_id) DO NOTHING;

    DELETE FROM clients
    WHERE entity_id::text NOT LIKE 'a000000%'
      AND entity_id::text NOT LIKE '33333333-3333-3333-3333-3333333333%';

    REFRESH MATERIALIZED VIEW mv_firm_kpi_summary;

    RETURN jsonb_build_object(
        'restored_baseline', 'S001_GOLDEN_WITH_SCALE_PRESERVED',
        'removed_cases',     v_removed_cases,
        'removed_ledger',    v_removed_ledger,
        'removed_proposals', v_removed_proposals,
        'removed_checks',    v_removed_checks,
        'elapsed_ms',        ROUND(EXTRACT(EPOCH FROM (clock_timestamp() - v_start_ts)) * 1000.0, 2)
    );
END;
$$;

-- ------------------------------------------------------------------------------
-- 7. Extend audit_trace_logs event_category CHECK to distinguish baseline probes
-- ------------------------------------------------------------------------------
ALTER TABLE audit_trace_logs
    DROP CONSTRAINT IF EXISTS audit_trace_logs_event_category_check;

ALTER TABLE audit_trace_logs
    ADD CONSTRAINT audit_trace_logs_event_category_check
    CHECK (event_category IN (
        'SECURITY_RLS_BLOCK',
        'SECURITY_RLS_PROBE',
        'CONFLICT_CHECK',
        'FINANCE_POST',
        'AI_RAG_TRACE',
        'HITL_APPROVAL',
        'OUTBOX_INGEST'
    ));

GRANT EXECUTE ON FUNCTION sp_reset_demo_sandbox() TO lexvault_app;
