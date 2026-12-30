-- ==============================================================================
-- V006：核心触发器、PL/pgSQL 存储过程与单引擎时态混合法律检索（Hybrid Temporal Legal RAG）
-- 1. trg_payment_ledger_immutable          （财务流水审计不可变触发器）
-- 2. sp_check_and_create_case_conflict_safe（WITH RECURSIVE 多层穿透 + 事务咨询锁 + 绝密脱敏）
-- 3. sp_allocate_payment                   （幂等校验 + FOR UPDATE 行锁 + 防超额核销）
-- 4. sp_reverse_payment                    （红冲冲正 + 防重复红冲）
-- 5. hybrid_legal_search                   （RLS 隔离 + 时态 daterange + GIN 全文 + HNSW 向量 + RRF 融合）
-- ==============================================================================

-- ------------------------------------------------------------------------------
-- 1. 触发器：强制保证 payment_ledger 硬不可变（禁止 UPDATE / DELETE）
-- ------------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION fn_forbid_payment_ledger_mutation()
RETURNS TRIGGER
LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'AUDIT_VIOLATION: payment_ledger is append-only immutable. Use sp_reverse_payment() for red-ink reversal.'
        USING ERRCODE = 'P0001';
END;
$$;

CREATE TRIGGER trg_payment_ledger_immutable
BEFORE UPDATE OR DELETE ON payment_ledger
FOR EACH ROW
EXECUTE FUNCTION fn_forbid_payment_ledger_mutation();

-- ------------------------------------------------------------------------------
-- 2. 存储过程：利益冲突安全立项（Conflict-Safe Case Intake）
--    破解律所「保密墙（Chinese Wall）与全所利冲检索」的两难悖论：
--    通过 SECURITY DEFINER 在 pg_advisory_xact_lock 事务级咨询锁保护下全所排查
--    在办案件及 3 跳股权关联图谱，同时在命中绝密案件冲突时对其标题执行脱敏！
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
    check_id       UUID,
    result_status  VARCHAR,
    created_case_id UUID,
    conflict_paths JSONB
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
BEGIN
    -- 若在 RLS 会话上下文下调用，校验调用方身份一致性（防止租户或律师身份伪造）
    v_ctx_firm := app_current_firm_id();
    v_ctx_lawyer := app_current_lawyer_id();
    IF v_ctx_firm IS NOT NULL AND v_ctx_firm <> p_firm_id THEN
        RAISE EXCEPTION 'SECURITY_VIOLATION: Firm context mismatch.' USING ERRCODE = '42501';
    END IF;
    IF v_ctx_lawyer IS NOT NULL AND v_ctx_lawyer <> p_applicant_lawyer THEN
        RAISE EXCEPTION 'SECURITY_VIOLATION: Lawyer context mismatch.' USING ERRCODE = '42501';
    END IF;

    -- 规范化实体对事务级咨询锁（Advisory Lock），防止并发双向对立立项（如甲诉乙与乙诉甲同时提交）
    v_lock_key := hashtextextended(
        p_firm_id::text || ':' ||
        LEAST(p_client_entity_id::text, p_opponent_entity_id::text) || ':' ||
        GREATEST(p_client_entity_id::text, p_opponent_entity_id::text),
        0
    );
    PERFORM pg_advisory_xact_lock(v_lock_key);

    -- 双向 3 跳股权/关联方递归穿透查询，内置数组查重环路保护（Cycle Protection）
    WITH RECURSIVE opp_graph(entity_id, depth, path_ids, path_names) AS (
        SELECT
            c.entity_id,
            0,
            ARRAY[c.entity_id],
            ARRAY[c.legal_name::text]
        FROM clients c
        WHERE c.entity_id = p_opponent_entity_id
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
        -- 冲突类型 1：本所当前正在代理拟立项案件的对手方（或其关联方）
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

        -- 冲突类型 2：本所当前正在作为对立方起诉/对抗拟立项案件的委托客户（或其关联方）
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

    -- 无利益冲突 -> 原子化创建案件主记录 + 主办律师 case_members 授权 + CLEAR 核查审计单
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

-- ------------------------------------------------------------------------------
-- 3. 存储过程：并发安全的幂等收款核销（Concurrent-Safe Idempotent Payment Allocation）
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
    v_existing_ledger UUID;
    v_invoice         RECORD;
    v_new_ledger_id   UUID;
    v_updated_paid    NUMERIC(14, 2);
    v_new_status      VARCHAR(20);
BEGIN
    IF p_amount IS NULL OR p_amount <= 0 THEN
        RAISE EXCEPTION 'INVALID_AMOUNT: Payment amount must be positive.' USING ERRCODE = '22023';
    END IF;

    -- 幂等性校验：若幂等键已存在则直接返回原核销结果
    SELECT pl.ledger_id INTO v_existing_ledger
    FROM payment_ledger pl
    WHERE pl.idempotency_key = p_idempotency_key;

    IF v_existing_ledger IS NOT NULL THEN
        SELECT fi.status, fi.paid_amount INTO v_invoice
        FROM fee_invoices fi
        WHERE fi.invoice_id = p_invoice_id;
        RETURN QUERY SELECT v_existing_ledger, v_invoice.status, v_invoice.paid_amount, true;
        RETURN;
    END IF;

    -- 对目标应收账单加行级排他锁（FOR UPDATE），防止并发核销导致超额收款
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

-- ------------------------------------------------------------------------------
-- 4. 存储过程：红冲冲正（Red-Ink Reversal）
-- ------------------------------------------------------------------------------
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
    v_orig         RECORD;
    v_alloc        RECORD;
    v_invoice      RECORD;
    v_rev_id       UUID;
    v_updated_paid NUMERIC(14, 2);
    v_new_status   VARCHAR(20);
BEGIN
    SELECT pl.ledger_id, pl.firm_id, pl.case_id, pl.entry_type, pl.amount
    INTO v_orig
    FROM payment_ledger pl
    WHERE pl.ledger_id = p_orig_ledger_id
      AND pl.firm_id = p_firm_id;

    IF NOT FOUND THEN
        RAISE EXCEPTION 'LEDGER_NOT_FOUND: Original ledger % not found.', p_orig_ledger_id USING ERRCODE = 'P0002';
    END IF;

    IF v_orig.entry_type <> 'RECEIPT' THEN
        RAISE EXCEPTION 'INVALID_REVERSAL: Only RECEIPT entries can be reversed.' USING ERRCODE = 'P0001';
    END IF;

    SELECT ia.invoice_id, ia.allocated_amount
    INTO v_alloc
    FROM invoice_allocations ia
    WHERE ia.ledger_id = p_orig_ledger_id;

    SELECT fi.invoice_id, fi.total_amount, fi.paid_amount, fi.status
    INTO v_invoice
    FROM fee_invoices fi
    WHERE fi.invoice_id = v_alloc.invoice_id
    FOR UPDATE;

    -- 插入负金额红冲流水（部分唯一索引防止对同一笔原始收款重复红冲）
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

    INSERT INTO invoice_allocations (ledger_id, invoice_id, allocated_amount)
    VALUES (v_rev_id, v_alloc.invoice_id, -v_alloc.allocated_amount);

    v_updated_paid := v_invoice.paid_amount - v_alloc.allocated_amount;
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

-- ------------------------------------------------------------------------------
-- 5. 存储函数：单引擎时态混合法律检索（RRF 倒数排名融合，k=60）
--    默认采用 SECURITY INVOKER -> 在 document_chunks 上严格强制执行 RLS 保密墙！
--    启用 pgvector 0.8+ 的 hnsw.iterative_scan = strict_order，防止条件过滤引发 HNSW 过度过滤（Over-filtering）。
-- ------------------------------------------------------------------------------
CREATE OR REPLACE FUNCTION hybrid_legal_search(
    p_case_id         UUID,
    p_query_segmented TEXT,
    p_query_vec       vector(1024),
    p_as_of_date      DATE DEFAULT CURRENT_DATE,
    p_top_k           INT  DEFAULT 10,
    p_include_statutes BOOLEAN DEFAULT true
)
RETURNS TABLE (
    source_type    TEXT,
    source_id      UUID,
    citation_label TEXT,
    content        TEXT,
    rrf_score      DOUBLE PRECISION,
    fts_rank       INT,
    vec_rank       INT
)
LANGUAGE plpgsql
VOLATILE
AS $$
BEGIN
    -- 启用严格有序迭代扫描，防止按 case_id / effective_period 过滤时出现 HNSW 召回不足（Over-filtering）
    PERFORM set_config('hnsw.iterative_scan', 'strict_order', true);

    RETURN QUERY
    WITH
    fts_chunks AS (
        SELECT
            dc.chunk_id,
            ROW_NUMBER() OVER (
                ORDER BY ts_rank_cd(dc.segmented_tsv, plainto_tsquery('simple', p_query_segmented)) DESC
            )::INT AS r_fts
        FROM document_chunks dc
        WHERE (p_case_id IS NULL OR dc.case_id = p_case_id)
          AND dc.is_latest_version = true
          AND p_query_segmented <> ''
          AND dc.segmented_tsv @@ plainto_tsquery('simple', p_query_segmented)
        LIMIT 30
    ),
    vec_chunks AS (
        SELECT
            dc.chunk_id,
            ROW_NUMBER() OVER (ORDER BY dc.embedding <=> p_query_vec)::INT AS r_vec
        FROM document_chunks dc
        WHERE (p_case_id IS NULL OR dc.case_id = p_case_id)
          AND dc.is_latest_version = true
        ORDER BY dc.embedding <=> p_query_vec
        LIMIT 30
    ),
    fused_chunks AS (
        SELECT
            'CASE_DOC'::TEXT AS source_type,
            dc.chunk_id      AS source_id,
            format('卷宗 P.%s §%s', dc.page_no, dc.para_index) AS citation_label,
            dc.raw_content   AS content,
            (
                COALESCE(1.0 / (60.0 + f.r_fts), 0.0) +
                COALESCE(1.0 / (60.0 + v.r_vec), 0.0)
            )::DOUBLE PRECISION AS rrf_score,
            f.r_fts          AS fts_rank,
            v.r_vec          AS vec_rank
        FROM document_chunks dc
        LEFT JOIN fts_chunks f ON dc.chunk_id = f.chunk_id
        LEFT JOIN vec_chunks v ON dc.chunk_id = v.chunk_id
        WHERE f.chunk_id IS NOT NULL OR v.chunk_id IS NOT NULL
    ),
    fts_statutes AS (
        SELECT
            sv.statute_ver_id,
            ROW_NUMBER() OVER (
                ORDER BY ts_rank_cd(sv.segmented_tsv, plainto_tsquery('simple', p_query_segmented)) DESC
            )::INT AS r_fts
        FROM statute_versions sv
        WHERE p_include_statutes
          AND sv.effective_period @> p_as_of_date
          AND p_query_segmented <> ''
          AND sv.segmented_tsv @@ plainto_tsquery('simple', p_query_segmented)
        LIMIT 20
    ),
    vec_statutes AS (
        SELECT
            sv.statute_ver_id,
            ROW_NUMBER() OVER (ORDER BY sv.embedding <=> p_query_vec)::INT AS r_vec
        FROM statute_versions sv
        WHERE p_include_statutes
          AND sv.effective_period @> p_as_of_date
        ORDER BY sv.embedding <=> p_query_vec
        LIMIT 20
    ),
    fused_statutes AS (
        SELECT
            'STATUTE'::TEXT AS source_type,
            sv.statute_ver_id AS source_id,
            format('%s(%s) %s', s.law_name, sv.version_tag, sv.article_no) AS citation_label,
            sv.content AS content,
            (
                COALESCE(1.0 / (60.0 + fs.r_fts), 0.0) +
                COALESCE(1.0 / (60.0 + vs.r_vec), 0.0)
            )::DOUBLE PRECISION AS rrf_score,
            fs.r_fts AS fts_rank,
            vs.r_vec AS vec_rank
        FROM statute_versions sv
        JOIN statutes s ON s.statute_id = sv.statute_id
        LEFT JOIN fts_statutes fs ON sv.statute_ver_id = fs.statute_ver_id
        LEFT JOIN vec_statutes vs ON sv.statute_ver_id = vs.statute_ver_id
        WHERE p_include_statutes
          AND (fs.statute_ver_id IS NOT NULL OR vs.statute_ver_id IS NOT NULL)
    )
    SELECT *
    FROM (
        SELECT * FROM fused_chunks
        UNION ALL
        SELECT * FROM fused_statutes
    ) combined
    ORDER BY combined.rrf_score DESC
    LIMIT p_top_k;
END;
$$;
