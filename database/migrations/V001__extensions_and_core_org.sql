-- ==============================================================================
-- V001: Extensions, Non-Privileged App Role, and Organization / Client Graph Tables
-- Tables: (1) firms, (2) lawyers, (3) clients, (4) entity_relations
-- ==============================================================================

CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS btree_gist;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'lexvault_app') THEN
        CREATE ROLE lexvault_app
            LOGIN
            PASSWORD 'lexvault_app_dev_pwd'
            NOSUPERUSER
            NOCREATEDB
            NOCREATEROLE
            NOINHERIT
            NOBYPASSRLS;
    END IF;
END
$$;

-- ------------------------------------------------------------------------------
-- Table 1: firms (律所/分所租户表)
-- ------------------------------------------------------------------------------
CREATE TABLE firms (
    firm_id      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    firm_name    VARCHAR(120) NOT NULL,
    license_no   VARCHAR(64)  NOT NULL UNIQUE,
    status       VARCHAR(20)  NOT NULL DEFAULT 'ACTIVE'
                     CHECK (status IN ('ACTIVE', 'SUSPENDED')),
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT now()
);

COMMENT ON TABLE  firms            IS '律所/分所租户主表';
COMMENT ON COLUMN firms.firm_id    IS '律所租户主键 UUID';
COMMENT ON COLUMN firms.license_no IS '律师事务所执业许可证号（全局唯一）';

-- ------------------------------------------------------------------------------
-- Table 2: lawyers (律师档案与执业费率表)
-- ------------------------------------------------------------------------------
CREATE TABLE lawyers (
    lawyer_id     UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    firm_id       UUID           NOT NULL REFERENCES firms(firm_id) ON DELETE RESTRICT,
    bar_no        VARCHAR(64)    NOT NULL UNIQUE,
    full_name     VARCHAR(80)    NOT NULL,
    email         VARCHAR(120)   NOT NULL UNIQUE,
    role          VARCHAR(24)    NOT NULL
                      CHECK (role IN ('PARTNER', 'SENIOR', 'ASSOCIATE', 'RISK_OFFICER', 'ADMIN')),
    department    VARCHAR(64)    NOT NULL DEFAULT '商事争议解决部',
    hourly_rate   NUMERIC(10, 2) NOT NULL CHECK (hourly_rate > 0),
    password_hash VARCHAR(255)   NOT NULL,
    is_active     BOOLEAN        NOT NULL DEFAULT true,
    created_at    TIMESTAMPTZ    NOT NULL DEFAULT now()
);

CREATE INDEX idx_lawyers_firm_role ON lawyers (firm_id, role);

COMMENT ON TABLE  lawyers             IS '律师档案、角色与标准小时费率表';
COMMENT ON COLUMN lawyers.hourly_rate IS '律师当前标准小时费率（元/小时）；工时入账时会快照留存';

-- ------------------------------------------------------------------------------
-- Table 3: clients (客户与对手方主体实体主表)
-- ------------------------------------------------------------------------------
CREATE TABLE clients (
    entity_id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    firm_id          UUID         NOT NULL REFERENCES firms(firm_id) ON DELETE RESTRICT,
    entity_type      VARCHAR(20)  NOT NULL CHECK (entity_type IN ('COMPANY', 'INDIVIDUAL')),
    legal_name       VARCHAR(200) NOT NULL,
    normalized_name  VARCHAR(200) NOT NULL,
    credit_code      VARCHAR(64),
    industry         VARCHAR(80),
    is_active_client BOOLEAN      NOT NULL DEFAULT true,
    created_at       TIMESTAMPTZ  NOT NULL DEFAULT now(),
    UNIQUE (firm_id, credit_code)
);

CREATE INDEX idx_clients_firm_name_trgm
    ON clients USING gin (normalized_name gin_trgm_ops);
CREATE INDEX idx_clients_firm_active
    ON clients (firm_id, is_active_client);

COMMENT ON TABLE  clients                 IS '客户及对方当事人实体统一主档（用于利益冲突图谱与模糊查重）';
COMMENT ON COLUMN clients.normalized_name IS '去空格/括号归一化主体名，建 pg_trgm GIN 索引防止名称变体绕过冲突检查';

-- ------------------------------------------------------------------------------
-- Table 4: entity_relations (主体关联关系图边表)
-- ------------------------------------------------------------------------------
CREATE TABLE entity_relations (
    relation_id    UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    firm_id        UUID          NOT NULL REFERENCES firms(firm_id) ON DELETE RESTRICT,
    from_entity_id UUID          NOT NULL REFERENCES clients(entity_id) ON DELETE CASCADE,
    to_entity_id   UUID          NOT NULL REFERENCES clients(entity_id) ON DELETE CASCADE,
    relation_type  VARCHAR(32)   NOT NULL
                       CHECK (relation_type IN ('PARENT_SUBSIDIARY', 'ACTUAL_CONTROLLER', 'AFFILIATE', 'GUARANTOR', 'SPOUSE')),
    equity_ratio   NUMERIC(5, 2) CHECK (equity_ratio IS NULL OR (equity_ratio >= 0 AND equity_ratio <= 100)),
    valid_from     DATE          NOT NULL DEFAULT CURRENT_DATE,
    valid_to       DATE,
    created_at     TIMESTAMPTZ   NOT NULL DEFAULT now(),
    CHECK (from_entity_id <> to_entity_id),
    CHECK (valid_to IS NULL OR valid_to >= valid_from)
);

CREATE INDEX idx_entity_rel_firm_from ON entity_relations (firm_id, from_entity_id);
CREATE INDEX idx_entity_rel_firm_to   ON entity_relations (firm_id, to_entity_id);

COMMENT ON TABLE entity_relations IS '企业股权穿透、实控人及关联方关系图边表（支持 WITH RECURSIVE 多层利益冲突核查）';
