-- ==============================================================================
-- V005: PostgreSQL Kernel-Level Row-Level Security ("Chinese Wall")
-- Fail-Closed Design: if `app.current_firm_id` or `app.current_lawyer_id` is not
-- set via `SET LOCAL` inside the active transaction, all protected tables return 0 rows.
-- ==============================================================================

-- Helper functions reading transaction-scoped session context safely (Fail-Closed -> NULL)
CREATE OR REPLACE FUNCTION app_current_firm_id() RETURNS UUID
LANGUAGE sql STABLE AS $$
    SELECT NULLIF(current_setting('app.current_firm_id', true), '')::uuid;
$$;

CREATE OR REPLACE FUNCTION app_current_lawyer_id() RETURNS UUID
LANGUAGE sql STABLE AS $$
    SELECT NULLIF(current_setting('app.current_lawyer_id', true), '')::uuid;
$$;

CREATE OR REPLACE FUNCTION app_current_role() RETURNS TEXT
LANGUAGE sql STABLE AS $$
    SELECT NULLIF(current_setting('app.current_role', true), '');
$$;

-- Non-recursive membership check helper
CREATE OR REPLACE FUNCTION app_is_case_member(p_case_id UUID) RETURNS BOOLEAN
LANGUAGE sql STABLE AS $$
    SELECT EXISTS (
        SELECT 1
        FROM case_members cm
        WHERE cm.case_id = p_case_id
          AND cm.firm_id = app_current_firm_id()
          AND cm.lawyer_id = app_current_lawyer_id()
    );
$$;

-- ------------------------------------------------------------------------------
-- 1. case_members: tenant-scoped, non-recursive policy
-- ------------------------------------------------------------------------------
ALTER TABLE case_members ENABLE ROW LEVEL SECURITY;
ALTER TABLE case_members FORCE ROW LEVEL SECURITY;

CREATE POLICY rls_case_members_select ON case_members
FOR SELECT
USING (
    firm_id = app_current_firm_id()
    AND (
        lawyer_id = app_current_lawyer_id()
        OR app_current_role() IN ('ADMIN', 'PARTNER', 'RISK_OFFICER')
    )
);

CREATE POLICY rls_case_members_write ON case_members
FOR ALL
USING (
    firm_id = app_current_firm_id()
    AND (
        lawyer_id = app_current_lawyer_id()
        OR app_current_role() IN ('ADMIN', 'PARTNER')
    )
)
WITH CHECK (
    firm_id = app_current_firm_id()
);

-- ------------------------------------------------------------------------------
-- 2. cases: strict Chinese Wall (confidential cases visible ONLY to explicit members)
-- ------------------------------------------------------------------------------
ALTER TABLE cases ENABLE ROW LEVEL SECURITY;
ALTER TABLE cases FORCE ROW LEVEL SECURITY;

CREATE POLICY rls_cases_select ON cases
FOR SELECT
USING (
    firm_id = app_current_firm_id()
    AND (
        lead_lawyer_id = app_current_lawyer_id()
        OR app_is_case_member(case_id)
        OR (NOT is_confidential AND app_current_role() IN ('ADMIN', 'RISK_OFFICER'))
    )
);

CREATE POLICY rls_cases_insert ON cases
FOR INSERT
WITH CHECK (
    firm_id = app_current_firm_id()
    AND (
        lead_lawyer_id = app_current_lawyer_id()
        OR app_current_role() IN ('ADMIN', 'PARTNER')
    )
);

CREATE POLICY rls_cases_update ON cases
FOR UPDATE
USING (
    firm_id = app_current_firm_id()
    AND (lead_lawyer_id = app_current_lawyer_id() OR app_is_case_member(case_id))
)
WITH CHECK (
    firm_id = app_current_firm_id()
);

-- ------------------------------------------------------------------------------
-- 3. case_milestones, documents, document_versions, document_chunks,
--    time_entries, ai_agent_checkpoints, ai_action_proposals
--    All enforce strict case_members Chinese Wall isolation!
-- ------------------------------------------------------------------------------
ALTER TABLE case_milestones ENABLE ROW LEVEL SECURITY;
ALTER TABLE case_milestones FORCE ROW LEVEL SECURITY;
CREATE POLICY rls_case_milestones_wall ON case_milestones
FOR ALL
USING (firm_id = app_current_firm_id() AND app_is_case_member(case_id))
WITH CHECK (firm_id = app_current_firm_id() AND app_is_case_member(case_id));

ALTER TABLE documents ENABLE ROW LEVEL SECURITY;
ALTER TABLE documents FORCE ROW LEVEL SECURITY;
CREATE POLICY rls_documents_wall ON documents
FOR ALL
USING (firm_id = app_current_firm_id() AND app_is_case_member(case_id))
WITH CHECK (firm_id = app_current_firm_id() AND app_is_case_member(case_id));

ALTER TABLE document_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE document_versions FORCE ROW LEVEL SECURITY;
CREATE POLICY rls_document_versions_wall ON document_versions
FOR ALL
USING (firm_id = app_current_firm_id() AND app_is_case_member(case_id))
WITH CHECK (firm_id = app_current_firm_id() AND app_is_case_member(case_id));

ALTER TABLE document_chunks ENABLE ROW LEVEL SECURITY;
ALTER TABLE document_chunks FORCE ROW LEVEL SECURITY;
CREATE POLICY rls_document_chunks_wall ON document_chunks
FOR ALL
USING (firm_id = app_current_firm_id() AND app_is_case_member(case_id))
WITH CHECK (firm_id = app_current_firm_id() AND app_is_case_member(case_id));

ALTER TABLE time_entries ENABLE ROW LEVEL SECURITY;
ALTER TABLE time_entries FORCE ROW LEVEL SECURITY;
CREATE POLICY rls_time_entries_wall ON time_entries
FOR ALL
USING (
    firm_id = app_current_firm_id()
    AND (
        lawyer_id = app_current_lawyer_id()
        OR app_is_case_member(case_id)
        OR app_current_role() IN ('PARTNER', 'ADMIN')
    )
)
WITH CHECK (
    firm_id = app_current_firm_id()
    AND (lawyer_id = app_current_lawyer_id() OR app_is_case_member(case_id))
);

ALTER TABLE ai_agent_checkpoints ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai_agent_checkpoints FORCE ROW LEVEL SECURITY;
CREATE POLICY rls_ai_checkpoints_wall ON ai_agent_checkpoints
FOR ALL
USING (firm_id = app_current_firm_id() AND app_is_case_member(case_id))
WITH CHECK (firm_id = app_current_firm_id() AND app_is_case_member(case_id));

ALTER TABLE ai_action_proposals ENABLE ROW LEVEL SECURITY;
ALTER TABLE ai_action_proposals FORCE ROW LEVEL SECURITY;
CREATE POLICY rls_ai_proposals_wall ON ai_action_proposals
FOR ALL
USING (firm_id = app_current_firm_id() AND app_is_case_member(case_id))
WITH CHECK (firm_id = app_current_firm_id() AND app_is_case_member(case_id));
