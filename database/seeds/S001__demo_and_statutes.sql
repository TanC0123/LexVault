-- ==============================================================================
-- S001: LexVault Golden Demo & Temporal Statute Seed Data
-- Deterministic UUIDs shared across Java Core, Python AI, Frontend, and Tests.
-- Uses 1024-dim unit basis vectors as deterministic placeholders until Sprint 3
-- replaces them with live BAAI/bge-m3 embeddings.
-- ==============================================================================

-- Helper: deterministic 1024-dim unit vector placing 1.0 at position p_axis (1..1024)
CREATE OR REPLACE FUNCTION _seed_unit_vec(p_axis INT) RETURNS vector(1024)
LANGUAGE plpgsql IMMUTABLE AS $$
DECLARE
    arr FLOAT4[] := array_fill(0.0::FLOAT4, ARRAY[1024]);
BEGIN
    arr[p_axis] := 1.0::FLOAT4;
    RETURN arr::vector(1024);
END;
$$;

-- ------------------------------------------------------------------------------
-- 1. Firm & Lawyers
-- ------------------------------------------------------------------------------
INSERT INTO firms (firm_id, firm_name, license_no, status) VALUES
('11111111-1111-1111-1111-111111111111', '星辰律师事务所（上海总所）', '31310000MD0198888X', 'ACTIVE')
ON CONFLICT (firm_id) DO NOTHING;

-- Demo login password for all 3 seed lawyers (BCrypt cost=10): LexVault@2026
INSERT INTO lawyers (lawyer_id, firm_id, bar_no, full_name, email, role, department, hourly_rate, password_hash) VALUES
('22222222-2222-2222-2222-222222222201', '11111111-1111-1111-1111-111111111111', '13101201610880001', '张伟', 'zhangwei@starlaw.cn', 'PARTNER',      '商事争议与并购部', 2800.00, '$2a$10$B2q3HgjTQbZdDKoRurqWtuCM00gIfJB6nat165eYwg6iTCy4dCd8m'),
('22222222-2222-2222-2222-222222222202', '11111111-1111-1111-1111-111111111111', '13101202011880002', '李敏', 'limin@starlaw.cn',    'ASSOCIATE',    '公司业务部',       1500.00, '$2a$10$B2q3HgjTQbZdDKoRurqWtuCM00gIfJB6nat165eYwg6iTCy4dCd8m'),
('22222222-2222-2222-2222-222222222203', '11111111-1111-1111-1111-111111111111', '13101201810880003', '王合规', 'wangcompliance@starlaw.cn', 'RISK_OFFICER', '风控合规部', 2000.00, '$2a$10$B2q3HgjTQbZdDKoRurqWtuCM00gIfJB6nat165eYwg6iTCy4dCd8m')
ON CONFLICT (lawyer_id) DO NOTHING;

-- ------------------------------------------------------------------------------
-- 2. Clients & Equity / Affiliate Relations (including 2-hop chain & cycle edge)
-- ------------------------------------------------------------------------------
INSERT INTO clients (entity_id, firm_id, entity_type, legal_name, normalized_name, credit_code, industry) VALUES
('33333333-3333-3333-3333-333333333301', '11111111-1111-1111-1111-111111111111', 'COMPANY', '星河智能科技有限公司',     '星河智能科技有限公司',   '91310000MA1FL00001', '人工智能与智能装备'),
('33333333-3333-3333-3333-333333333302', '11111111-1111-1111-1111-111111111111', 'COMPANY', '星河机器人有限公司',       '星河机器人有限公司',     '91310000MA1FL00002', '工业机器人'),
('33333333-3333-3333-3333-333333333303', '11111111-1111-1111-1111-111111111111', 'COMPANY', '宏远精密制造有限公司',     '宏远精密制造有限公司',   '91320500MA1FL00003', '精密制造'),
('33333333-3333-3333-3333-333333333304', '11111111-1111-1111-1111-111111111111', 'COMPANY', '蓝鲸资本管理合伙企业',     '蓝鲸资本管理合伙企业',   '91310000MA1FL00004', '私募股权并购'),
('33333333-3333-3333-3333-333333333305', '11111111-1111-1111-1111-111111111111', 'COMPANY', '云巅半导体有限公司',       '云巅半导体有限公司',     '91440300MA1FL00005', '集成电路'),
('33333333-3333-3333-3333-333333333306', '11111111-1111-1111-1111-111111111111', 'COMPANY', '循环控股甲有限公司',       '循环控股甲有限公司',     '91310000MA1FL00006', '综合控股'),
('33333333-3333-3333-3333-333333333307', '11111111-1111-1111-1111-111111111111', 'COMPANY', '循环控股乙有限公司',       '循环控股乙有限公司',     '91310000MA1FL00007', '综合控股'),
('33333333-3333-3333-3333-333333333308', '11111111-1111-1111-1111-111111111111', 'COMPANY', '晨曦新能源科技有限公司',   '晨曦新能源科技有限公司', '91330100MA1FL00008', '新能源'),
('33333333-3333-3333-3333-333333333309', '11111111-1111-1111-1111-111111111111', 'COMPANY', '鼎盛物流集团有限公司',     '鼎盛物流集团有限公司',   '91310000MA1FL00009', '现代物流')
ON CONFLICT (entity_id) DO NOTHING;

-- 星河智能科技 -> 控股 85% -> 星河机器人
-- 循环控股甲 <-> 循环控股乙 (cycle safety test!)
INSERT INTO entity_relations (relation_id, firm_id, from_entity_id, to_entity_id, relation_type, equity_ratio) VALUES
('34444444-4444-4444-4444-444444444401', '11111111-1111-1111-1111-111111111111', '33333333-3333-3333-3333-333333333301', '33333333-3333-3333-3333-333333333302', 'PARENT_SUBSIDIARY', 85.00),
('34444444-4444-4444-4444-444444444402', '11111111-1111-1111-1111-111111111111', '33333333-3333-3333-3333-333333333306', '33333333-3333-3333-3333-333333333307', 'AFFILIATE',         30.00),
('34444444-4444-4444-4444-444444444403', '11111111-1111-1111-1111-111111111111', '33333333-3333-3333-3333-333333333307', '33333333-3333-3333-3333-333333333306', 'AFFILIATE',         25.00)
ON CONFLICT (relation_id) DO NOTHING;

-- ------------------------------------------------------------------------------
-- 3. Golden Demo Cases & Case Members (Chinese Wall)
-- ------------------------------------------------------------------------------
INSERT INTO cases (case_id, firm_id, case_no, title, case_type, client_entity_id, opponent_entity_id, lead_lawyer_id, is_confidential, status) VALUES
('44444444-4444-4444-4444-444444444401', '11111111-1111-1111-1111-111111111111', 'LX-2026-COM-001', '星河智能科技诉宏远精密设备采购合同纠纷案', 'COMMERCIAL_LITIGATION',
 '33333333-3333-3333-3333-333333333301', '33333333-3333-3333-3333-333333333303', '22222222-2222-2222-2222-222222222201', false, 'ACTIVE'),
('44444444-4444-4444-4444-444444444402', '11111111-1111-1111-1111-111111111111', 'LX-2026-MA-002',  '蓝鲸资本收购云巅半导体绝密并购项目 (Project Falcon)', 'M_AND_A',
 '33333333-3333-3333-3333-333333333304', '33333333-3333-3333-3333-333333333305', '22222222-2222-2222-2222-222222222201', true,  'ACTIVE')
ON CONFLICT (case_id) DO NOTHING;

-- Case A: 张伟(LEAD) + 李敏(CO_COUNSEL)
-- Case B (CONFIDENTIAL): ONLY 张伟(LEAD)! 李敏 & 王合规 are NOT members!
INSERT INTO case_members (case_id, lawyer_id, firm_id, member_role, can_view_finance) VALUES
('44444444-4444-4444-4444-444444444401', '22222222-2222-2222-2222-222222222201', '11111111-1111-1111-1111-111111111111', 'LEAD',       true),
('44444444-4444-4444-4444-444444444401', '22222222-2222-2222-2222-222222222202', '11111111-1111-1111-1111-111111111111', 'CO_COUNSEL', false),
('44444444-4444-4444-4444-444444444402', '22222222-2222-2222-2222-222222222201', '11111111-1111-1111-1111-111111111111', 'LEAD',       true)
ON CONFLICT (case_id, lawyer_id) DO NOTHING;

-- ------------------------------------------------------------------------------
-- 4. Documents, Immutable Versions, and Chunks (including Secret Bait Chunk!)
-- ------------------------------------------------------------------------------
INSERT INTO documents (doc_id, firm_id, case_id, doc_category, title, current_version_no, created_by) VALUES
('55555555-5555-5555-5555-555555555501', '11111111-1111-1111-1111-111111111111', '44444444-4444-4444-4444-444444444401', 'CONTRACT', '高精度数控设备采购合同（终版）', 1, '22222222-2222-2222-2222-222222222201'),
('55555555-5555-5555-5555-555555555502', '11111111-1111-1111-1111-111111111111', '44444444-4444-4444-4444-444444444402', 'CONTRACT', 'Project Falcon 股权收购意向书（绝密）', 1, '22222222-2222-2222-2222-222222222201')
ON CONFLICT (doc_id) DO NOTHING;

INSERT INTO document_versions (version_id, firm_id, case_id, doc_id, version_no, file_name, storage_uri, sha256_hash, index_status, uploaded_by) VALUES
('56666666-6666-6666-6666-666666666601', '11111111-1111-1111-1111-111111111111', '44444444-4444-4444-4444-444444444401', '55555555-5555-5555-5555-555555555501', 1,
 '星河_宏远_设备采购合同.pdf', 'local://cases/LX-2026-COM-001/v1_contract.pdf', repeat('a', 64), 'INDEXED', '22222222-2222-2222-2222-222222222201'),
('56666666-6666-6666-6666-666666666602', '11111111-1111-1111-1111-111111111111', '44444444-4444-4444-4444-444444444402', '55555555-5555-5555-5555-555555555502', 1,
 'Project_Falcon_LOI_Confidential.pdf', 'local://cases/LX-2026-MA-002/v1_loi.pdf', repeat('b', 64), 'INDEXED', '22222222-2222-2222-2222-222222222201')
ON CONFLICT (version_id) DO NOTHING;

INSERT INTO document_chunks (chunk_id, firm_id, case_id, doc_id, version_id, is_latest_version, page_no, para_index, raw_content, segmented_text, embedding, metadata) VALUES
('57777777-7777-7777-7777-777777777701', '11111111-1111-1111-1111-111111111111', '44444444-4444-4444-4444-444444444401', '55555555-5555-5555-5555-555555555501', '56666666-6666-6666-6666-666666666601',
 true, 3, 2,
 '第七条第二款（违约金条款）：若卖方宏远精密制造有限公司逾期交货超过30日，应向买方星河智能科技有限公司支付合同总价款45%的违约金。',
 '第七条 第二款 违约金 条款 卖方 宏远 精密 制造 逾期 交货 超过 30日 买方 星河 智能 科技 支付 合同 总价款 45% 违约金',
 _seed_unit_vec(1), '{"clause":"7.2","risk":"EXCESSIVE_PENALTY"}'::jsonb),
('57777777-7777-7777-7777-777777777702', '11111111-1111-1111-1111-111111111111', '44444444-4444-4444-4444-444444444402', '55555555-5555-5555-5555-555555555502', '56666666-6666-6666-6666-666666666602',
 true, 1, 1,
 '【绝密核心条款】蓝鲸资本管理合伙企业拟收购云巅半导体有限公司60%控股权，本次并购初步报价为人民币3.85亿元，交易代号Project Falcon。',
 '绝密 核心 条款 蓝鲸 资本 收购 云巅 半导体 60% 控股权 并购 初步 报价 人民币 3.85亿元 交易 代号 Project Falcon',
 _seed_unit_vec(2), '{"classification":"TOP_SECRET","project_code":"Falcon"}'::jsonb)
ON CONFLICT (chunk_id) DO NOTHING;

-- ------------------------------------------------------------------------------
-- 5. Public Temporal Statutes (Company Law 2018 vs 2023 + Civil Code + Civil Proc)
-- ------------------------------------------------------------------------------
INSERT INTO statutes (statute_id, law_name, law_code, category, issuing_authority) VALUES
('66666666-6666-6666-6666-666666666601', '中华人民共和国公司法',       'CN-LAW-COMPANY',   'CORPORATE', '全国人民代表大会常务委员会'),
('66666666-6666-6666-6666-666666666602', '中华人民共和国民法典',       'CN-LAW-CIVILCODE', 'CIVIL',     '全国人民代表大会'),
('66666666-6666-6666-6666-666666666603', '中华人民共和国民事诉讼法',   'CN-LAW-CIVILPROC', 'PROCEDURE', '全国人民代表大会常务委员会')
ON CONFLICT (statute_id) DO NOTHING;

INSERT INTO statute_versions (statute_ver_id, statute_id, version_tag, article_no, effective_period, is_repealed, content, segmented_text, embedding) VALUES
-- Company Law 2018 (Repealed on 2024-07-01)
('67777777-7777-7777-7777-777777777701', '66666666-6666-6666-6666-666666666601', '2018修正版', '第二十八条',
 '[2018-10-26, 2024-07-01)'::daterange, true,
 '股东应当按期足额缴纳公司章程中规定的各自所认缴的出资额（2018版未设定统一5年认缴法定期限）。',
 '股东 按期 足额 缴纳 公司章程 规定 认缴 出资额 注册资本 认缴 期限 2018版 无统一 5年 限制',
 _seed_unit_vec(10)),
-- Company Law 2023 Revision (Effective from 2024-07-01)
('67777777-7777-7777-7777-777777777702', '66666666-6666-6666-6666-666666666601', '2023修订版', '第四十七条',
 '[2024-07-01, infinity)'::daterange, false,
 '全体股东认缴的出资额由股东按照公司章程的规定自公司成立之日起五年内缴足。',
 '全体 股东 认缴 出资额 公司章程 规定 公司 成立 之日起 五年内 5年内 缴足 注册资本 认缴 期限',
 _seed_unit_vec(10)),
-- Civil Code Art. 584 & 585
('67777777-7777-7777-7777-777777777703', '66666666-6666-6666-6666-666666666602', '2020颁布版', '第五百八十四条',
 '[2021-01-01, infinity)'::daterange, false,
 '当事人一方不履行合同义务或者履行合同义务不符合约定，造成对方损失的，损失赔偿额应当相当于因违约所造成的损失，包括合同履行后可以获得的利益。',
 '民法典 第五百八十四条 当事人 不履行 合同 义务 违约 损失 赔偿额 可得利益 损失',
 _seed_unit_vec(1)),
('67777777-7777-7777-7777-777777777704', '66666666-6666-6666-6666-666666666602', '2020颁布版', '第五百八十五条',
 '[2021-01-01, infinity)'::daterange, false,
 '约定的违约金低于造成的损失的，人民法院或者仲裁机构可以根据当事人的请求予以增加；约定的违约金过分高于造成的损失的，人民法院或者仲裁机构可以根据当事人的请求予以适当减少。',
 '民法典 第五百八十五条 约定 违约金 过分高于 损失 人民法院 仲裁机构 请求 适当 减少 违约金 过高 调减',
 _seed_unit_vec(1)),
-- Civil Procedure Law Art. 171
('67777777-7777-7777-7777-777777777705', '66666666-6666-6666-6666-666666666603', '2023修正版', '第一百七十一条',
 '[2024-01-01, infinity)'::daterange, false,
 '当事人不服地方人民法院第一审判决的，有权在判决书送达之日起十五日内向上一级人民法院提起上诉；不服裁定的，有权在裁定书送达之日起十日内提起上诉。',
 '民事诉讼法 第一百七十一条 一审 判决 送达 十五日 15日 上诉期 裁定 十日 10日 上诉',
 _seed_unit_vec(11))
ON CONFLICT (statute_ver_id) DO NOTHING;

-- ------------------------------------------------------------------------------
-- 6. Billing Agreement, Invoice, Time Entries & Multi-Month Partitioned Audit Seeds
-- ------------------------------------------------------------------------------
INSERT INTO billing_agreements (agreement_id, firm_id, case_id, billing_mode, contract_amount, terms_json) VALUES
('77777777-7777-7777-7777-777777777701', '11111111-1111-1111-1111-111111111111', '44444444-4444-4444-4444-444444444401', 'FIXED_STAGE', 200000.00,
 '{"stages":[{"name":"一审立案阶段","amount":100000},{"name":"庭审与判决阶段","amount":100000}]}'::jsonb)
ON CONFLICT (agreement_id) DO NOTHING;

INSERT INTO fee_invoices (invoice_id, firm_id, case_id, agreement_id, invoice_no, total_amount, paid_amount, status, due_date) VALUES
('88888888-8888-8888-8888-888888888801', '11111111-1111-1111-1111-111111111111', '44444444-4444-4444-4444-444444444401', '77777777-7777-7777-7777-777777777701',
 'INV-2026-0001', 100000.00, 0.00, 'ISSUED', '2026-12-31')
ON CONFLICT (invoice_id) DO NOTHING;

INSERT INTO time_entries (entry_id, firm_id, case_id, lawyer_id, work_date, billable_hours, rate_snapshot, description, approval_status) VALUES
('99999999-9999-9999-9999-999999999901', '11111111-1111-1111-1111-111111111111', '44444444-4444-4444-4444-444444444401', '22222222-2222-2222-2222-222222222201',
 '2026-12-01', 3.50, 2800.00, '审查宏远精密设备采购合同并起草起诉状核心诉求', 'APPROVED')
ON CONFLICT (entry_id) DO NOTHING;

INSERT INTO audit_trace_logs (created_at, firm_id, lawyer_id, event_category, sql_or_action, latency_ms, token_in, token_out, cache_hit, detail_json) VALUES
('2026-05-15 10:00:00+08', '11111111-1111-1111-1111-111111111111', '22222222-2222-2222-2222-222222222201', 'AI_RAG_TRACE', 'hybrid_legal_search', 34.50, 620, 310, false, '{"partition_test":"2026_05"}'::jsonb),
('2026-12-07 14:30:00+08', '11111111-1111-1111-1111-111111111111', '22222222-2222-2222-2222-222222222201', 'AI_RAG_TRACE', 'redis_semantic_cache', 16.20, 0,   0,   true,  '{"partition_test":"2026_12"}'::jsonb);

-- Drop temporary seed helper and refresh KPI materialized view
DROP FUNCTION _seed_unit_vec(INT);
REFRESH MATERIALIZED VIEW mv_firm_kpi_summary;
