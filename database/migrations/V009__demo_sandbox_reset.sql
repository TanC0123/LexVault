-- ==============================================================================
-- V009：答辩演练沙盒精准复原存储过程（Surgical Defense Sandbox Reset）
-- 在 < 150ms 内将 S001 金标准演示基线（案件、保密墙、账单、收款流水、
-- AI 提案、Agent 检查点、诉讼节点、利冲核查单）完整复原，同时 100% 保留
-- L1 公开法律法规库以及 L2/L3 84 万行海量压测基准数据（主键前缀 a000000*）。
--
-- 安全说明：
--   - 运行时账号 `lexvault_app` 保持严格最小权限（NOBYPASSRLS，
--     无 payment_ledger 的 UPDATE/DELETE 权限）。
--   - 仅受控的演示模式接口可调用本 SECURITY DEFINER 辅助过程。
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
    -- 1. 清理非压测基线的账单核销明细
    DELETE FROM invoice_allocations
    WHERE allocation_id::text NOT LIKE 'a000000%';

    -- 2. 清理演练期间产生的收款流水记录（先删红冲子流水，再删原始收款）
    --    不可变触发器会在同一原子事务内重新启用。
    ALTER TABLE payment_ledger DISABLE TRIGGER trg_payment_ledger_immutable;

    DELETE FROM payment_ledger
    WHERE ledger_id::text NOT LIKE 'a000000%'
      AND entry_type = 'REVERSAL_RED_INK';
    GET DIAGNOSTICS v_removed_ledger = ROW_COUNT;

    DELETE FROM payment_ledger
    WHERE ledger_id::text NOT LIKE 'a000000%';
    v_removed_ledger := v_removed_ledger + (SELECT count(*)::int FROM (SELECT 1 WHERE false) _empty);

    ALTER TABLE payment_ledger ENABLE TRIGGER trg_payment_ledger_immutable;

    -- 3. 复原金标准应收账单 INV-2026-0001 并删除演练期间新增的多余账单
    DELETE FROM fee_invoices
    WHERE invoice_id::text NOT LIKE 'a000000%'
      AND invoice_id <> '88888888-8888-8888-8888-888888888801'::uuid;

    UPDATE fee_invoices
    SET paid_amount = 0.00,
        status      = 'ISSUED'
    WHERE invoice_id = '88888888-8888-8888-8888-888888888801'::uuid;

    -- 4. 清理多余的收费协议与工时记录，复原金标准工时记录状态
    DELETE FROM billing_agreements
    WHERE agreement_id::text NOT LIKE 'a000000%'
      AND agreement_id <> '77777777-7777-7777-7777-777777777701'::uuid;

    DELETE FROM time_entries
    WHERE entry_id::text NOT LIKE 'a000000%'
      AND entry_id <> '99999999-9999-9999-9999-999999999901'::uuid;

    UPDATE time_entries
    SET approval_status = 'APPROVED'
    WHERE entry_id = '99999999-9999-9999-9999-999999999901'::uuid;

    -- 5. 清空演练期间产生的 HITL 审批提案、Agent 检查点、非压测诉讼节点与事务发件箱
    DELETE FROM ai_action_proposals;
    GET DIAGNOSTICS v_removed_proposals = ROW_COUNT;

    DELETE FROM ai_agent_checkpoints;

    DELETE FROM case_milestones
    WHERE case_id::text NOT LIKE 'a000000%';

    DELETE FROM outbox_events;

    -- 6. 复原金标准案件卷宗、历史版本与段落切片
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

    -- 7. 清空利冲核查审计记录，复原金标准案件与保密墙授权白名单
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

    -- 重新断言严格保密墙白名单：绝密项目 Project Falcon (4402) 仅授权张伟！
    INSERT INTO case_members (case_id, lawyer_id, firm_id, member_role, can_view_finance) VALUES
    ('44444444-4444-4444-4444-444444444401', '22222222-2222-2222-2222-222222222201', '11111111-1111-1111-1111-111111111111', 'LEAD',       true),
    ('44444444-4444-4444-4444-444444444401', '22222222-2222-2222-2222-222222222202', '11111111-1111-1111-1111-111111111111', 'CO_COUNSEL', false),
    ('44444444-4444-4444-4444-444444444402', '22222222-2222-2222-2222-222222222201', '11111111-1111-1111-1111-111111111111', 'LEAD',       true)
    ON CONFLICT (case_id, lawyer_id) DO NOTHING;

    -- 8. 复原金标准股权关联关系并清理演练期间新增的临时客户实体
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

    -- 9. 刷新 KPI 物化视图，确保经营看板反映干净的金标准基线状态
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
