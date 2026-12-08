-- ==============================================================================
-- V002: Cases, Case Team Authorization (RLS Anchor), Conflict Checks, Milestones
-- Tables: (5) cases, (6) case_members, (7) conflict_checks, (8) case_milestones
-- ==============================================================================

-- ------------------------------------------------------------------------------
-- Table 5: cases (案件主表 — 启用 RLS)
-- ------------------------------------------------------------------------------
CREATE TABLE cases (
    case_id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    firm_id            UUID         NOT NULL REFERENCES firms(firm_id) ON DELETE RESTRICT,
    case_no            VARCHAR(64)  NOT NULL UNIQUE,
    title              VARCHAR(200) NOT NULL,
    case_type          VARCHAR(40)  NOT NULL
                           CHECK (case_type IN ('COMMERCIAL_LITIGATION', 'M_AND_A', 'LABOR', 'IP', 'CORPORATE_ADVISORY')),
    client_entity_id   UUID         NOT NULL REFERENCES clients(entity_id) ON DELETE RESTRICT,
    opponent_entity_id UUID         REFERENCES clients(entity_id) ON DELETE RESTRICT,
    lead_lawyer_id     UUID         NOT NULL REFERENCES lawyers(lawyer_id) ON DELETE RESTRICT,
    is_confidential    BOOLEAN      NOT NULL DEFAULT false,
    status             VARCHAR(24)  NOT NULL DEFAULT 'ACTIVE'
                           CHECK (status IN ('DRAFT', 'ACTIVE', 'SUSPENDED', 'CLOSED')),
    opened_at          TIMESTAMPTZ  NOT NULL DEFAULT now(),
    closed_at          TIMESTAMPTZ,
    CHECK (opponent_entity_id IS NULL OR client_entity_id <> opponent_entity_id)
);

CREATE INDEX idx_cases_firm_status   ON cases (firm_id, status);
CREATE INDEX idx_cases_firm_client   ON cases (firm_id, client_entity_id);
CREATE INDEX idx_cases_firm_opponent ON cases (firm_id, opponent_entity_id);
CREATE INDEX idx_cases_lead_lawyer   ON cases (lead_lawyer_id);

COMMENT ON TABLE  cases                 IS '律所案件主表（启用 PostgreSQL RLS 法律防火墙）';
COMMENT ON COLUMN cases.is_confidential IS '绝密保密墙开关（Chinese Wall），开启后仅 case_members 显式授权成员可见';

-- ------------------------------------------------------------------------------
-- Table 6: case_members (案件承办团队与 RLS 授权锚点表)
-- ------------------------------------------------------------------------------
CREATE TABLE case_members (
    case_id          UUID        NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    lawyer_id        UUID        NOT NULL REFERENCES lawyers(lawyer_id) ON DELETE RESTRICT,
    firm_id          UUID        NOT NULL REFERENCES firms(firm_id) ON DELETE RESTRICT,
    member_role      VARCHAR(24) NOT NULL
                         CHECK (member_role IN ('LEAD', 'CO_COUNSEL', 'PARALEGAL', 'OBSERVER')),
    can_view_finance BOOLEAN     NOT NULL DEFAULT false,
    granted_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (case_id, lawyer_id)
);

CREATE INDEX idx_case_members_lawyer_case ON case_members (lawyer_id, case_id);
CREATE INDEX idx_case_members_firm        ON case_members (firm_id);

COMMENT ON TABLE case_members IS '案件团队授权矩阵表（PostgreSQL RLS 策略核心判定锚点）';

-- ------------------------------------------------------------------------------
-- Table 7: conflict_checks (利益冲突审查单表)
-- ------------------------------------------------------------------------------
CREATE TABLE conflict_checks (
    check_id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    firm_id             UUID        NOT NULL REFERENCES firms(firm_id) ON DELETE RESTRICT,
    case_id             UUID        REFERENCES cases(case_id) ON DELETE SET NULL,
    applicant_lawyer_id UUID        NOT NULL REFERENCES lawyers(lawyer_id) ON DELETE RESTRICT,
    client_entity_id    UUID        NOT NULL REFERENCES clients(entity_id) ON DELETE RESTRICT,
    opponent_entity_id  UUID        NOT NULL REFERENCES clients(entity_id) ON DELETE RESTRICT,
    result_status       VARCHAR(24) NOT NULL
                            CHECK (result_status IN ('CLEAR', 'CONFLICT_BLOCKED', 'WAIVED_BY_PARTNER')),
    hit_paths_json      JSONB       NOT NULL DEFAULT '[]'::jsonb,
    checked_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_conflict_checks_firm_time ON conflict_checks (firm_id, checked_at DESC);

COMMENT ON TABLE  conflict_checks                IS '立项前利益冲突核查审计单（记录递归命中的关联链路）';
COMMENT ON COLUMN conflict_checks.hit_paths_json IS 'WITH RECURSIVE 命中的多层关联方冲突路径 JSON';

-- ------------------------------------------------------------------------------
-- Table 8: case_milestones (诉讼节点与法定时效表 — 启用 RLS)
-- ------------------------------------------------------------------------------
CREATE TABLE case_milestones (
    milestone_id       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    firm_id            UUID         NOT NULL REFERENCES firms(firm_id) ON DELETE RESTRICT,
    case_id            UUID         NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    stage_name         VARCHAR(64)  NOT NULL,
    title              VARCHAR(200) NOT NULL,
    due_date           DATE         NOT NULL,
    priority           VARCHAR(24)  NOT NULL DEFAULT 'NORMAL'
                           CHECK (priority IN ('STATUTORY_REDLINE', 'HIGH', 'NORMAL')),
    status             VARCHAR(20)  NOT NULL DEFAULT 'PENDING'
                           CHECK (status IN ('PENDING', 'COMPLETED', 'OVERDUE')),
    source_proposal_id UUID,
    completed_at       TIMESTAMPTZ,
    created_at         TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX idx_milestones_case_due ON case_milestones (case_id, due_date);
CREATE INDEX idx_milestones_firm_redline
    ON case_milestones (firm_id, due_date)
    WHERE status = 'PENDING';

COMMENT ON TABLE  case_milestones                    IS '案件诉讼节点与法定时效预警表（支持 AI HITL 提案审批溯源落库）';
COMMENT ON COLUMN case_milestones.source_proposal_id IS '若由办案 Agent 提取并经律师审批入库，指向 ai_action_proposals.proposal_id';
