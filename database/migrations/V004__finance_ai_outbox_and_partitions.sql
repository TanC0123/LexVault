-- ==============================================================================
-- V004: Time Billing, Immutable Red-Ink Finance, Outbox, AI HITL, Monthly Partitions
-- Tables: (14) time_entries, (15) billing_agreements, (16) fee_invoices,
--         (17) payment_ledger, (18) invoice_allocations, (19) outbox_events,
--         (20) ai_agent_checkpoints, (21) ai_action_proposals,
--         (22) audit_trace_logs (Partitioned) + MV mv_firm_kpi_summary
-- ==============================================================================

-- ------------------------------------------------------------------------------
-- Table 14: time_entries (律师工时与费率快照表 — 启用 RLS)
-- ------------------------------------------------------------------------------
CREATE TABLE time_entries (
    entry_id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    firm_id            UUID           NOT NULL REFERENCES firms(firm_id) ON DELETE RESTRICT,
    case_id            UUID           NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    lawyer_id          UUID           NOT NULL REFERENCES lawyers(lawyer_id) ON DELETE RESTRICT,
    work_date          DATE           NOT NULL,
    billable_hours     NUMERIC(6, 2)  NOT NULL CHECK (billable_hours > 0 AND billable_hours <= 24),
    rate_snapshot      NUMERIC(10, 2) NOT NULL CHECK (rate_snapshot > 0),
    description        TEXT           NOT NULL,
    approval_status    VARCHAR(20)    NOT NULL DEFAULT 'DRAFT'
                           CHECK (approval_status IN ('DRAFT', 'SUBMITTED', 'APPROVED', 'BILLED')),
    source_proposal_id UUID,
    created_at         TIMESTAMPTZ    NOT NULL DEFAULT now()
);

CREATE INDEX idx_time_entries_case_status ON time_entries (case_id, approval_status);
CREATE INDEX idx_time_entries_lawyer_date ON time_entries (lawyer_id, work_date DESC);

COMMENT ON TABLE  time_entries               IS '律师可计费工时记录表（刻意反范式快照 rate_snapshot 防止费率变动污染历史账单）';
COMMENT ON COLUMN time_entries.rate_snapshot IS '工时填报时的律师小时费率快照';

-- ------------------------------------------------------------------------------
-- Table 15: billing_agreements (案件收费协议与阶段方案表)
-- ------------------------------------------------------------------------------
CREATE TABLE billing_agreements (
    agreement_id    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    firm_id         UUID           NOT NULL REFERENCES firms(firm_id) ON DELETE RESTRICT,
    case_id         UUID           NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    billing_mode    VARCHAR(24)    NOT NULL
                        CHECK (billing_mode IN ('HOURLY', 'FIXED_STAGE', 'CONTINGENCY')),
    contract_amount NUMERIC(14, 2) NOT NULL CHECK (contract_amount >= 0),
    terms_json      JSONB          NOT NULL DEFAULT '{}'::jsonb,
    signed_at       DATE           NOT NULL DEFAULT CURRENT_DATE,
    created_at      TIMESTAMPTZ    NOT NULL DEFAULT now()
);

CREATE INDEX idx_billing_agreements_case ON billing_agreements (case_id);

COMMENT ON TABLE billing_agreements IS '案件委托代理收费协议表（支持按小时、分阶段固定与风险代理模式）';

-- ------------------------------------------------------------------------------
-- Table 16: fee_invoices (应收账单表)
-- ------------------------------------------------------------------------------
CREATE TABLE fee_invoices (
    invoice_id   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    firm_id      UUID           NOT NULL REFERENCES firms(firm_id) ON DELETE RESTRICT,
    case_id      UUID           NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    agreement_id UUID           REFERENCES billing_agreements(agreement_id) ON DELETE SET NULL,
    invoice_no   VARCHAR(64)    NOT NULL UNIQUE,
    total_amount NUMERIC(14, 2) NOT NULL CHECK (total_amount > 0),
    paid_amount  NUMERIC(14, 2) NOT NULL DEFAULT 0,
    status       VARCHAR(20)    NOT NULL DEFAULT 'ISSUED'
                     CHECK (status IN ('ISSUED', 'PARTIAL_PAID', 'PAID', 'VOID')),
    due_date     DATE           NOT NULL,
    issued_at    TIMESTAMPTZ    NOT NULL DEFAULT now(),
    CHECK (paid_amount >= 0 AND paid_amount <= total_amount)
);

CREATE INDEX idx_fee_invoices_firm_status ON fee_invoices (firm_id, status, due_date);
CREATE INDEX idx_fee_invoices_case        ON fee_invoices (case_id);

COMMENT ON TABLE fee_invoices IS '律所应收账单表（受 CHECK 约束与存储过程 FOR UPDATE 保护，杜绝超额核销）';

-- ------------------------------------------------------------------------------
-- Table 17: payment_ledger (不可变收款与红冲冲正流水表)
-- ------------------------------------------------------------------------------
CREATE TABLE payment_ledger (
    ledger_id       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    firm_id         UUID           NOT NULL REFERENCES firms(firm_id) ON DELETE RESTRICT,
    case_id         UUID           NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    idempotency_key VARCHAR(120)   NOT NULL UNIQUE,
    entry_type      VARCHAR(24)    NOT NULL
                        CHECK (entry_type IN ('RECEIPT', 'REVERSAL_RED_INK')),
    amount          NUMERIC(14, 2) NOT NULL,
    ref_ledger_id   UUID           REFERENCES payment_ledger(ledger_id) ON DELETE RESTRICT,
    remark          TEXT,
    operator_id     UUID           NOT NULL REFERENCES lawyers(lawyer_id) ON DELETE RESTRICT,
    received_at     TIMESTAMPTZ    NOT NULL DEFAULT now(),
    CHECK (
        (entry_type = 'RECEIPT' AND amount > 0 AND ref_ledger_id IS NULL)
        OR
        (entry_type = 'REVERSAL_RED_INK' AND amount < 0 AND ref_ledger_id IS NOT NULL)
    )
);

-- 同一笔原始收款流水绝对不允许被重复红冲两次
CREATE UNIQUE INDEX uq_payment_ledger_single_reversal
    ON payment_ledger (ref_ledger_id)
    WHERE entry_type = 'REVERSAL_RED_INK';
CREATE INDEX idx_payment_ledger_firm_time
    ON payment_ledger (firm_id, received_at DESC);

COMMENT ON TABLE  payment_ledger                 IS '不可变财务收款与红冲冲正流水表（触发器禁止 UPDATE/DELETE）';
COMMENT ON COLUMN payment_ledger.idempotency_key IS '并发收款核销幂等键，防止网络重试导致重复入账';

-- ------------------------------------------------------------------------------
-- Table 18: invoice_allocations (收款-账单核销明细表)
-- ------------------------------------------------------------------------------
CREATE TABLE invoice_allocations (
    allocation_id    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    ledger_id        UUID           NOT NULL REFERENCES payment_ledger(ledger_id) ON DELETE RESTRICT,
    invoice_id       UUID           NOT NULL REFERENCES fee_invoices(invoice_id) ON DELETE RESTRICT,
    allocated_amount NUMERIC(14, 2) NOT NULL CHECK (allocated_amount <> 0),
    allocated_at     TIMESTAMPTZ    NOT NULL DEFAULT now()
);

CREATE INDEX idx_allocations_invoice ON invoice_allocations (invoice_id);
CREATE INDEX idx_allocations_ledger  ON invoice_allocations (ledger_id);

COMMENT ON TABLE invoice_allocations IS '收款/红冲流水与应收账单多对多核销关联表';

-- ------------------------------------------------------------------------------
-- Table 19: outbox_events (事务发件箱表 — Java -> Redis Stream -> Python Worker)
-- ------------------------------------------------------------------------------
CREATE TABLE outbox_events (
    event_id       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    firm_id        UUID        NOT NULL REFERENCES firms(firm_id) ON DELETE RESTRICT,
    aggregate_type VARCHAR(40) NOT NULL,
    aggregate_id   UUID        NOT NULL,
    event_type     VARCHAR(64) NOT NULL,
    payload        JSONB       NOT NULL,
    status         VARCHAR(16) NOT NULL DEFAULT 'NEW'
                       CHECK (status IN ('NEW', 'SENT', 'DONE', 'DEAD')),
    retry_count    INT         NOT NULL DEFAULT 0 CHECK (retry_count >= 0),
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    processed_at   TIMESTAMPTZ
);

CREATE INDEX idx_outbox_pending
    ON outbox_events (status, created_at)
    WHERE status IN ('NEW', 'SENT');

COMMENT ON TABLE outbox_events IS 'Transactional Outbox 本地事务发件箱表，保障 Java 业务落库与 Python 向量化最终一致';

-- ------------------------------------------------------------------------------
-- Table 20: ai_agent_checkpoints (Agent 会话与步骤持久化表 — 启用 RLS)
-- ------------------------------------------------------------------------------
CREATE TABLE ai_agent_checkpoints (
    checkpoint_id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    firm_id       UUID        NOT NULL REFERENCES firms(firm_id) ON DELETE RESTRICT,
    session_id    UUID        NOT NULL,
    case_id       UUID        NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    lawyer_id     UUID        NOT NULL REFERENCES lawyers(lawyer_id) ON DELETE RESTRICT,
    step_no       INT         NOT NULL CHECK (step_no >= 1),
    node_name     VARCHAR(64) NOT NULL,
    state_json    JSONB       NOT NULL,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (session_id, step_no)
);

CREATE INDEX idx_checkpoints_case_session ON ai_agent_checkpoints (case_id, session_id, step_no DESC);

COMMENT ON TABLE ai_agent_checkpoints IS '办案 Agent 状态机检查点持久化表（支持断点续传与全流程回溯审计）';

-- ------------------------------------------------------------------------------
-- Table 21: ai_action_proposals (HITL 人工审批提案表 — 启用 RLS)
-- ------------------------------------------------------------------------------
CREATE TABLE ai_action_proposals (
    proposal_id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    firm_id            UUID        NOT NULL REFERENCES firms(firm_id) ON DELETE RESTRICT,
    case_id            UUID        NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    session_id         UUID        NOT NULL,
    proposal_type      VARCHAR(32) NOT NULL
                           CHECK (proposal_type IN ('ADD_MILESTONE', 'CONTRACT_RISK_FLAG', 'DRAFT_TIME_ENTRY')),
    title              VARCHAR(200) NOT NULL,
    structured_payload JSONB       NOT NULL,
    citations_json     JSONB       NOT NULL DEFAULT '[]'::jsonb,
    status             VARCHAR(20) NOT NULL DEFAULT 'PENDING'
                           CHECK (status IN ('PENDING', 'APPROVED', 'REJECTED')),
    reviewed_by        UUID        REFERENCES lawyers(lawyer_id) ON DELETE SET NULL,
    reviewed_at        TIMESTAMPTZ,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_proposals_case_status ON ai_action_proposals (case_id, status, created_at DESC);

-- 补齐 case_milestones / time_entries 到 ai_action_proposals 的溯源外键
ALTER TABLE case_milestones
    ADD CONSTRAINT fk_milestones_source_proposal
    FOREIGN KEY (source_proposal_id) REFERENCES ai_action_proposals(proposal_id) ON DELETE SET NULL;

ALTER TABLE time_entries
    ADD CONSTRAINT fk_time_entries_source_proposal
    FOREIGN KEY (source_proposal_id) REFERENCES ai_action_proposals(proposal_id) ON DELETE SET NULL;

COMMENT ON TABLE ai_action_proposals IS 'AI 办案建议待人工审批表（禁止 AI 直接裸改核心表，经律师审批后由 Java ACID 事务正式入库）';

-- ------------------------------------------------------------------------------
-- Table 22: audit_trace_logs (按月 Range Partitioning 审计与 AI 可观测日志表)
-- ------------------------------------------------------------------------------
CREATE TABLE audit_trace_logs (
    log_id         UUID        NOT NULL DEFAULT gen_random_uuid(),
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    firm_id        UUID        NOT NULL,
    lawyer_id      UUID,
    event_category VARCHAR(32) NOT NULL
                       CHECK (event_category IN (
                           'SECURITY_RLS_BLOCK',
                           'CONFLICT_CHECK',
                           'FINANCE_POST',
                           'AI_RAG_TRACE',
                           'HITL_APPROVAL',
                           'OUTBOX_INGEST'
                       )),
    sql_or_action  VARCHAR(160) NOT NULL,
    latency_ms     NUMERIC(10, 2) NOT NULL DEFAULT 0,
    token_in       INT          NOT NULL DEFAULT 0,
    token_out      INT          NOT NULL DEFAULT 0,
    cache_hit      BOOLEAN      NOT NULL DEFAULT false,
    detail_json    JSONB        NOT NULL DEFAULT '{}'::jsonb,
    PRIMARY KEY (log_id, created_at)
) PARTITION BY RANGE (created_at);

-- 预建 2026-01 ~ 2027-02 共 14 个按月分区 + DEFAULT 兜底分区
CREATE TABLE audit_trace_logs_2026_01 PARTITION OF audit_trace_logs FOR VALUES FROM ('2026-01-01 00:00:00+08') TO ('2026-02-01 00:00:00+08');
CREATE TABLE audit_trace_logs_2026_02 PARTITION OF audit_trace_logs FOR VALUES FROM ('2026-02-01 00:00:00+08') TO ('2026-03-01 00:00:00+08');
CREATE TABLE audit_trace_logs_2026_03 PARTITION OF audit_trace_logs FOR VALUES FROM ('2026-03-01 00:00:00+08') TO ('2026-04-01 00:00:00+08');
CREATE TABLE audit_trace_logs_2026_04 PARTITION OF audit_trace_logs FOR VALUES FROM ('2026-04-01 00:00:00+08') TO ('2026-05-01 00:00:00+08');
CREATE TABLE audit_trace_logs_2026_05 PARTITION OF audit_trace_logs FOR VALUES FROM ('2026-05-01 00:00:00+08') TO ('2026-06-01 00:00:00+08');
CREATE TABLE audit_trace_logs_2026_06 PARTITION OF audit_trace_logs FOR VALUES FROM ('2026-06-01 00:00:00+08') TO ('2026-07-01 00:00:00+08');
CREATE TABLE audit_trace_logs_2026_07 PARTITION OF audit_trace_logs FOR VALUES FROM ('2026-07-01 00:00:00+08') TO ('2026-08-01 00:00:00+08');
CREATE TABLE audit_trace_logs_2026_08 PARTITION OF audit_trace_logs FOR VALUES FROM ('2026-08-01 00:00:00+08') TO ('2026-09-01 00:00:00+08');
CREATE TABLE audit_trace_logs_2026_09 PARTITION OF audit_trace_logs FOR VALUES FROM ('2026-09-01 00:00:00+08') TO ('2026-10-01 00:00:00+08');
CREATE TABLE audit_trace_logs_2026_10 PARTITION OF audit_trace_logs FOR VALUES FROM ('2026-10-01 00:00:00+08') TO ('2026-11-01 00:00:00+08');
CREATE TABLE audit_trace_logs_2026_11 PARTITION OF audit_trace_logs FOR VALUES FROM ('2026-11-01 00:00:00+08') TO ('2026-12-01 00:00:00+08');
CREATE TABLE audit_trace_logs_2026_12 PARTITION OF audit_trace_logs FOR VALUES FROM ('2026-12-01 00:00:00+08') TO ('2027-01-01 00:00:00+08');
CREATE TABLE audit_trace_logs_2027_01 PARTITION OF audit_trace_logs FOR VALUES FROM ('2027-01-01 00:00:00+08') TO ('2027-02-01 00:00:00+08');
CREATE TABLE audit_trace_logs_2027_02 PARTITION OF audit_trace_logs FOR VALUES FROM ('2027-02-01 00:00:00+08') TO ('2027-03-01 00:00:00+08');
CREATE TABLE audit_trace_logs_default PARTITION OF audit_trace_logs DEFAULT;

CREATE INDEX idx_audit_firm_cat_time ON audit_trace_logs (firm_id, event_category, created_at DESC);

COMMENT ON TABLE audit_trace_logs IS '按月 Range 分区安全审计与 AI 可观测日志表（支持分区裁剪与冷分区归档）';

-- ------------------------------------------------------------------------------
-- Materialized View: mv_firm_kpi_summary (支持无锁 CONCURRENTLY 刷新的合伙人经营看板)
-- ------------------------------------------------------------------------------
CREATE MATERIALIZED VIEW mv_firm_kpi_summary AS
SELECT
    l.firm_id,
    l.lawyer_id,
    l.full_name                                                            AS lawyer_name,
    l.department,
    COUNT(DISTINCT c.case_id)                                              AS total_cases,
    COALESCE(SUM(DISTINCT ba.contract_amount), 0)::NUMERIC(14, 2)          AS total_contract_amount,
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
LEFT JOIN billing_agreements ba
    ON ba.case_id = c.case_id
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
    inv.total_invoiced, inv.total_paid,
    te.total_billable_hours, te.total_billable_value,
    ai.total_ai_calls, ai.cache_hits, ai.total_tokens;

CREATE UNIQUE INDEX uq_mv_firm_kpi_summary ON mv_firm_kpi_summary (firm_id, lawyer_id);

COMMENT ON MATERIALIZED VIEW mv_firm_kpi_summary IS '律所合伙人创收/回款/工时/AI 成本聚合看板（支持 REFRESH MATERIALIZED VIEW CONCURRENTLY 无锁刷新）';
