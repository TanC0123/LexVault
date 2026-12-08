-- ==============================================================================
-- V003: Immutable Case Documents, Temporal Statutes, and 1024-dim BGE-M3 Vectors
-- Tables: (9) documents, (10) document_versions, (11) document_chunks,
--         (12) statutes, (13) statute_versions
-- ==============================================================================

-- ------------------------------------------------------------------------------
-- Table 9: documents (案件卷宗与合同主表 — 启用 RLS)
-- ------------------------------------------------------------------------------
CREATE TABLE documents (
    doc_id             UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    firm_id            UUID         NOT NULL REFERENCES firms(firm_id) ON DELETE RESTRICT,
    case_id            UUID         NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    doc_category       VARCHAR(32)  NOT NULL
                           CHECK (doc_category IN ('PLEADING', 'CONTRACT', 'EVIDENCE', 'RULING', 'MEMO')),
    title              VARCHAR(240) NOT NULL,
    current_version_no INT          NOT NULL DEFAULT 1 CHECK (current_version_no >= 1),
    created_by         UUID         NOT NULL REFERENCES lawyers(lawyer_id) ON DELETE RESTRICT,
    created_at         TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX idx_documents_case_cat ON documents (case_id, doc_category);

COMMENT ON TABLE documents IS '案件卷宗与合同文书主表（支持多版本不可变归档）';

-- ------------------------------------------------------------------------------
-- Table 10: document_versions (不可变文书版本与 SHA-256 指纹表 — 启用 RLS)
-- ------------------------------------------------------------------------------
CREATE TABLE document_versions (
    version_id   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    firm_id      UUID         NOT NULL REFERENCES firms(firm_id) ON DELETE RESTRICT,
    case_id      UUID         NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    doc_id       UUID         NOT NULL REFERENCES documents(doc_id) ON DELETE CASCADE,
    version_no   INT          NOT NULL CHECK (version_no >= 1),
    file_name    VARCHAR(255) NOT NULL,
    storage_uri  TEXT         NOT NULL,
    sha256_hash  CHAR(64)     NOT NULL,
    index_status VARCHAR(20)  NOT NULL DEFAULT 'PENDING'
                     CHECK (index_status IN ('PENDING', 'PARSING', 'INDEXED', 'FAILED')),
    uploaded_by  UUID         NOT NULL REFERENCES lawyers(lawyer_id) ON DELETE RESTRICT,
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
    UNIQUE (doc_id, version_no)
);

CREATE INDEX idx_doc_versions_case_status ON document_versions (case_id, index_status);

COMMENT ON TABLE  document_versions             IS '文书不可变历史版本表（记录 SHA-256 防篡改指纹与异步向量化状态）';
COMMENT ON COLUMN document_versions.sha256_hash IS '文书二进制内容 SHA-256 摘要，保障电子证据完整性';

-- ------------------------------------------------------------------------------
-- Table 11: document_chunks (结构化段落切片与多模向量/全文检索表 — 启用 RLS)
-- Vector dimension = 1024 (BAAI/bge-m3)
-- ------------------------------------------------------------------------------
CREATE TABLE document_chunks (
    chunk_id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    firm_id           UUID         NOT NULL REFERENCES firms(firm_id) ON DELETE RESTRICT,
    case_id           UUID         NOT NULL REFERENCES cases(case_id) ON DELETE CASCADE,
    doc_id            UUID         NOT NULL REFERENCES documents(doc_id) ON DELETE CASCADE,
    version_id        UUID         NOT NULL REFERENCES document_versions(version_id) ON DELETE CASCADE,
    is_latest_version BOOLEAN      NOT NULL DEFAULT true,
    page_no           INT          NOT NULL CHECK (page_no >= 1),
    para_index        INT          NOT NULL CHECK (para_index >= 1),
    raw_content       TEXT         NOT NULL,
    segmented_text    TEXT         NOT NULL,
    segmented_tsv     TSVECTOR     GENERATED ALWAYS AS (to_tsvector('simple', segmented_text)) STORED,
    embedding         vector(1024) NOT NULL,
    metadata          JSONB        NOT NULL DEFAULT '{}'::jsonb,
    created_at        TIMESTAMPTZ  NOT NULL DEFAULT now(),
    -- 幂等约束：防止 Outbox Worker 重复消费产生重复切片
    UNIQUE (version_id, page_no, para_index)
);

CREATE INDEX idx_chunks_case_latest
    ON document_chunks (case_id, is_latest_version);
CREATE INDEX idx_chunks_tsv_gin
    ON document_chunks USING gin (segmented_tsv);
CREATE INDEX idx_chunks_raw_trgm
    ON document_chunks USING gin (raw_content gin_trgm_ops);
CREATE INDEX idx_chunks_embedding_hnsw
    ON document_chunks USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

COMMENT ON TABLE  document_chunks                IS '案件文书段落切片与 BAAI/bge-m3 (1024维) 多模检索表（启用 RLS 硬隔离）';
COMMENT ON COLUMN document_chunks.segmented_text IS '由 Python Worker 使用 jieba 预分词的空格分隔文本，自动生成 GIN 索引 tsvector';
COMMENT ON COLUMN document_chunks.embedding      IS 'BAAI/bge-m3 1024 维语义向量，建 HNSW 余弦距离索引';

-- ------------------------------------------------------------------------------
-- Table 12: statutes (法律法规主表 — 公共只读知识库)
-- ------------------------------------------------------------------------------
CREATE TABLE statutes (
    statute_id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    law_name          VARCHAR(160) NOT NULL UNIQUE,
    law_code          VARCHAR(64)  NOT NULL UNIQUE,
    category          VARCHAR(32)  NOT NULL
                          CHECK (category IN ('CIVIL', 'CORPORATE', 'LABOR', 'PROCEDURE', 'DATA_SECURITY')),
    issuing_authority VARCHAR(120) NOT NULL,
    created_at        TIMESTAMPTZ  NOT NULL DEFAULT now()
);

COMMENT ON TABLE statutes IS '国家公开法律法规主档（公共只读，供时态混合检索关联）';

-- ------------------------------------------------------------------------------
-- Table 13: statute_versions (法条时态版本表 — GIST 排除约束防时间重叠)
-- ------------------------------------------------------------------------------
CREATE TABLE statute_versions (
    statute_ver_id   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    statute_id       UUID         NOT NULL REFERENCES statutes(statute_id) ON DELETE CASCADE,
    version_tag      VARCHAR(40)  NOT NULL,
    article_no       VARCHAR(40)  NOT NULL,
    effective_period DATERANGE    NOT NULL,
    is_repealed      BOOLEAN      NOT NULL DEFAULT false,
    content          TEXT         NOT NULL,
    segmented_text   TEXT         NOT NULL,
    segmented_tsv    TSVECTOR     GENERATED ALWAYS AS (to_tsvector('simple', segmented_text)) STORED,
    embedding        vector(1024) NOT NULL,
    created_at       TIMESTAMPTZ  NOT NULL DEFAULT now(),
    CHECK (NOT isempty(effective_period)),
    -- 数据库内核级时态完整性：同一法律的同一法条，生效日期区间绝对不可重叠
    CONSTRAINT excl_statute_article_no_overlap
        EXCLUDE USING gist (
            statute_id WITH =,
            article_no WITH =,
            effective_period WITH &&
        )
);

CREATE INDEX idx_statute_ver_period_gist
    ON statute_versions USING gist (effective_period);
CREATE INDEX idx_statute_ver_tsv_gin
    ON statute_versions USING gin (segmented_tsv);
CREATE INDEX idx_statute_ver_embedding_hnsw
    ON statute_versions USING hnsw (embedding vector_cosine_ops)
    WITH (m = 16, ef_construction = 64);

COMMENT ON TABLE  statute_versions                  IS '法律法规条文时态版本表（支持 Temporal RAG 自动排除废止旧法条）';
COMMENT ON COLUMN statute_versions.effective_period IS '生效日期区间 [生效日, 废止日)，通过 btree_gist EXCLUDE 约束杜绝时间重叠';
