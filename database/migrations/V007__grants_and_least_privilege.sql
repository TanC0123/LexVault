-- ==============================================================================
-- V007：运行时角色 `lexvault_app` 最小权限授权（Least-Privilege Grants）
-- 纵深防御（Defense in Depth）：
--   - `lexvault_app` 不具备 SUPERUSER 且带有 NOBYPASSRLS（严格受 RLS 策略约束）
--   - 除触发器拦截外，显式撤销 `payment_ledger` 的 UPDATE/DELETE 权限
--   - `statutes` / `statute_versions` 对运行时查询仅开放只读 SELECT 权限
-- ==============================================================================

GRANT USAGE ON SCHEMA public TO lexvault_app;

-- 标准业务操作表授权
GRANT SELECT, INSERT, UPDATE, DELETE ON
    firms,
    lawyers,
    clients,
    entity_relations,
    cases,
    case_members,
    conflict_checks,
    case_milestones,
    documents,
    document_versions,
    document_chunks,
    time_entries,
    billing_agreements,
    fee_invoices,
    invoice_allocations,
    outbox_events,
    ai_agent_checkpoints,
    ai_action_proposals
TO lexvault_app;

-- 仅追加财务流水表与按月分区审计日志表：严禁 UPDATE / DELETE
GRANT SELECT, INSERT ON payment_ledger TO lexvault_app;
REVOKE UPDATE, DELETE ON payment_ledger FROM lexvault_app;

GRANT SELECT, INSERT ON audit_trace_logs TO lexvault_app;
REVOKE UPDATE, DELETE ON audit_trace_logs FROM lexvault_app;

-- 公共只读法律法规库 + 合伙人 KPI 物化视图
GRANT SELECT ON statutes, statute_versions, mv_firm_kpi_summary TO lexvault_app;

-- 存储函数与存储过程执行权限
GRANT EXECUTE ON FUNCTION
    app_current_firm_id(),
    app_current_lawyer_id(),
    app_current_role(),
    app_is_case_member(UUID),
    sp_check_and_create_case_conflict_safe(UUID, UUID, VARCHAR, VARCHAR, VARCHAR, UUID, UUID, BOOLEAN),
    sp_allocate_payment(UUID, UUID, NUMERIC, VARCHAR, UUID, TEXT),
    sp_reverse_payment(UUID, UUID, VARCHAR, UUID, TEXT),
    hybrid_legal_search(UUID, TEXT, vector, DATE, INT, BOOLEAN)
TO lexvault_app;
