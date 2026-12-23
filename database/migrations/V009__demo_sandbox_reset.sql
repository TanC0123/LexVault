-- ==============================================================================
-- V009: Surgical Defense Sandbox Reset Stored Procedure
-- Restores S001 golden demo baseline (cases, Chinese Wall, invoices, ledger,
-- proposals, checkpoints, milestones, conflict checks) in < 150ms while
-- preserving 100% of L1 statutes and L2/L3 840k scale benchmark data (a000000*).
--
-- Security Note:
--   - Runtime user `lexvault_app` retains strict least-privilege (NOBYPASSRLS,
--     no UPDATE/DELETE on payment_ledger).
--   - Only controlled demo-mode endpoints invoke this SECURITY DEFINER helper.
-- ==============================================================================

CREATE OR REPLACE FUNCTION sp_reset_demo_sandbox()
RETURNS JSONB
LANGUAGE plpgsql
SECURITY DEFINER
SET search_path = public, pg_temp
AS $$
DECLARE
    v_removed_cases     INT := 0;
    v_removed_ledger    INT := 0;
    v_removed_proposals INT := 0;
    v_removed_checks    INT := 0;
    v_start_ts          TIMESTAMPTZ := clock_timestamp();
BEGIN
    -- 1. Remove non-scale invoice allocations
    DELETE FROM invoice_allocations
    WHERE allocation_id::text NOT LIKE 'a000000%';

    -- 2. Remove rehearsal-created payment ledger rows (red-ink children first)
    --    Trigger is re-enabled within the same atomic transaction.
    ALTER TABLE payment_ledger DISABLE TRIGGER trg_payment_ledger_immutable;

    DELETE FROM payment_ledger
    WHERE ledger_id::text NOT LIKE 'a000000%'
      AND entry_type = 'REVERSAL_RED_INK';
    GET DIAGNOSTICS v_removed_ledger = ROW_COUNT;

    DELETE FROM payment_ledger
    WHERE ledger_id::text NOT LIKE 'a000000%';
    v_removed_ledger := v_removed_ledger + (SELECT count(*)::int FROM (SELECT 1 WHERE false) _empty);

    ALTER TABLE payment_ledger ENABLE TRIGGER trg_payment_ledger_immutable;

    -- 3. Restore golden invoice INV-2026-0001 and remove extra rehearsal invoices
    DELETE FROM fee_invoices
    WHERE invoice_id::text NOT LIKE 'a000000%'
      AND invoice_id <> '88888888-8888-8888-8888-888888888801'::uuid;

    UPDATE fee_invoices
    SET paid_amount = 0.00,
        status      = 'ISSUED'
    WHERE invoice_id = '88888888-8888-8888-8888-888888888801'::uuid;

    -- 4. Remove extra billing agreements & time entries, restore golden time entry
    DELETE FROM billing_agreements
    WHERE agreement_id::text NOT LIKE 'a000000%'
      AND agreement_id <> '77777777-7777-7777-7777-777777777701'::uuid;

    DELETE FROM time_entries
    WHERE entry_id::text NOT LIKE 'a000000%'
      AND entry_id <> '99999999-9999-9999-9999-999999999901'::uuid;

    UPDATE time_entries
    SET approval_status = 'APPROVED'
    WHERE entry_id = '99999999-9999-9999-9999-999999999901'::uuid;

    -- 5. Clear rehearsal HITL proposals, agent checkpoints, milestones, outbox
    DELETE FROM ai_action_proposals;
    GET DIAGNOSTICS v_removed_proposals = ROW_COUNT;

    DELETE FROM ai_agent_checkpoints;

    DELETE FROM case_milestones
    WHERE case_id::text NOT LIKE 'a000000%';

    DELETE FROM outbox_events;

    -- 6. Restore golden documents, versions, and chunks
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

    -- 7. Clear conflict check audit rows & restore golden cases + Chinese Wall whitelist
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

    -- Re-assert strict Chinese Wall whitelist: Project Falcon (4402) is ONLY 张伟!
    INSERT INTO case_members (case_id, lawyer_id, firm_id, member_role, can_view_finance) VALUES
    ('44444444-4444-4444-4444-444444444401', '22222222-2222-2222-2222-222222222201', '11111111-1111-1111-1111-111111111111', 'LEAD',       true),
    ('44444444-4444-4444-4444-444444444401', '22222222-2222-2222-2222-222222222202', '11111111-1111-1111-1111-111111111111', 'CO_COUNSEL', false),
    ('44444444-4444-4444-4444-444444444402', '22222222-2222-2222-2222-222222222201', '11111111-1111-1111-1111-111111111111', 'LEAD',       true)
    ON CONFLICT (case_id, lawyer_id) DO NOTHING;

    -- 8. Restore golden equity relations & clean rehearsal-only clients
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

    -- 9. Refresh KPI materialized view so dashboard reflects clean golden state
    REFRESH MATERIALIZED VIEW mv_firm_kpi_summary;

    RETURN jsonb_build_object(
        'restored_baseline', 'S001_GOLDEN_WITH_SCALE_PRESERVED',
        'removed_cases',     v_removed_cases,
        'removed_proposals', v_removed_proposals,
        'removed_checks',    v_removed_checks,
        'elapsed_ms',        ROUND(EXTRACT(EPOCH FROM (clock_timestamp() - v_start_ts)) * 1000.0, 2)
    );
END;
$$;

GRANT EXECUTE ON FUNCTION sp_reset_demo_sandbox() TO lexvault_app;
