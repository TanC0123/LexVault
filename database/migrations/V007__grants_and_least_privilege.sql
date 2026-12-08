-- ==============================================================================
-- V007: Least-Privilege Grants for Runtime Role `lexvault_app`
-- Defense in Depth:
--   - `lexvault_app` has NO SUPERUSER and NO BYPASSRLS (strictly bound by RLS)
--   - `payment_ledger` has UPDATE/DELETE explicitly revoked (in addition to trigger)
--   - `statutes` / `statute_versions` are SELECT-only for runtime queries
-- ==============================================================================

GRANT USAGE ON SCHEMA public TO lexvault_app;

-- Standard operational tables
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

-- Append-only ledger & partitioned audit logs: NO UPDATE / NO DELETE
GRANT SELECT, INSERT ON payment_ledger TO lexvault_app;
REVOKE UPDATE, DELETE ON payment_ledger FROM lexvault_app;

GRANT SELECT, INSERT ON audit_trace_logs TO lexvault_app;
REVOKE UPDATE, DELETE ON audit_trace_logs FROM lexvault_app;

-- Read-only public statute corpus + KPI materialized view
GRANT SELECT ON statutes, statute_versions, mv_firm_kpi_summary TO lexvault_app;

-- Execute permissions on stored functions / procedures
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
