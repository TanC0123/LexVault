#!/usr/bin/env python3
"""
LexVault Sprint 5 — Three-Tier Enterprise Scale Data Builder (W5.1)

Builds the complete L1 + L2 + L3 dataset defined in `docs/03_海量数据构建与合成方案.md`
without touching any S001 golden demo accounts, cases, clients, invoices, or L1 statutes:

  - L1 (Golden Demo & Temporal Statutes): ensured via `seed_statutes_l1.py`
  - L2 (Enterprise OLTP & Equity Graph via psycopg3 COPY):
      * 12 synthetic scale lawyers (preserving 3 golden demo lawyers)
      * 5,000 clients/entities (incl. 50 near-duplicate names for pg_trgm testing)
      * 12,000 entity_relations (incl. 200 3-4 hop chains & 10 explicit shareholding cycles)
      * 10,000 cases + 10,000 case_members
      * 50,000 time_entries (with historical rate_snapshot)
      * 10,000 billing_agreements + 15,000 fee_invoices
      * 15,000 payment_ledger (13,500 RECEIPT + 1,500 REVERSAL_RED_INK) + 15,000 invoice_allocations
        strictly conserving SUM(allocated_amount) == paid_amount <= total_amount
  - L3 (Scale Vector & Partitioned Audit Logs):
      * 10,000 documents + 10,000 document_versions + 200,000 document_chunks
        with Perturbed Real 1024-dim Embeddings (anchored to real L1 legal vectors +
        controlled Gaussian noise sigma in [0.02, 0.08] + L2 normalization) streamed
        via PostgreSQL BINARY COPY, followed by bulk HNSW / GIN index build
      * 500,000 audit_trace_logs spread evenly across 12 monthly partitions (2026-01..2026-12)
        generated in-DB via `generate_series`

All synthetic rows use deterministic UUID prefixes (`a000000*` / `22222222-...23xx`) and
historical timestamps (`2025-01 ~ 2026-11` for business records, `2026-01 ~ 2026-12-07` for
audit logs) so golden demo data always stays at the top of UI listings and `--reset-scale`
can cleanly wipe and rebuild synthetic data idempotently.

Usage:
  services/ai-python/.venv/bin/python benchmarks/seed_scale_data.py
  services/ai-python/.venv/bin/python benchmarks/seed_scale_data.py --scale-factor 0.05
  services/ai-python/.venv/bin/python benchmarks/seed_scale_data.py --clean-only
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import struct
import sys
import time
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any
from uuid import UUID

import jieba
import numpy as np
import psycopg

REPO_ROOT = Path(__file__).resolve().parents[1]
AI_SERVICE_DIR = REPO_ROOT / "services" / "ai-python"
if str(AI_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(AI_SERVICE_DIR))
if str(REPO_ROOT / "benchmarks") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "benchmarks"))

from seed_statutes_l1 import seed_l1_statutes

PG_HOST = os.getenv("POSTGRES_HOST", "127.0.0.1")
PG_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
PG_DB = os.getenv("POSTGRES_DB", "lexvault")
MIGRATOR_USER = os.getenv("POSTGRES_MIGRATOR_USER", "lexvault_migrator")
MIGRATOR_PWD = os.getenv("POSTGRES_MIGRATOR_PASSWORD", "lexvault_migrator_dev_pwd")

FIRM_ID = UUID("11111111-1111-1111-1111-111111111111")
DEMO_PASSWORD_HASH = "$2a$10$B2q3HgjTQbZdDKoRurqWtuCM00gIfJB6nat165eYwg6iTCy4dCd8m"
PG_EPOCH = datetime(2000, 1, 1, tzinfo=timezone.utc)
CN_TZ = timezone(timedelta(hours=8))

# Deterministic UUID namespace prefixes for clean idempotent teardown
PFX_CLIENT = "a0000001-0000-4000-8000-"
PFX_RELATION = "a0000002-0000-4000-8000-"
PFX_CASE = "a0000003-0000-4000-8000-"
PFX_DOC = "a0000004-0000-4000-8000-"
PFX_VERSION = "a0000005-0000-4000-8000-"
PFX_CHUNK = "a0000006-0000-4000-8000-"
PFX_TIME = "a0000007-0000-4000-8000-"
PFX_AGREEMENT = "a0000008-0000-4000-8000-"
PFX_INVOICE = "a0000009-0000-4000-8000-"
PFX_LEDGER = "a000000a-0000-4000-8000-"
PFX_ALLOC = "a000000b-0000-4000-8000-"

SCALE_LAWYERS: list[tuple[str, str, str, str, str, str, float]] = [
    ("22222222-2222-2222-2222-222222222301", "13101201510990101", "陈明远", "chenmingyuan@starlaw.cn", "PARTNER", "商事争议与并购部", 3000.00),
    ("22222222-2222-2222-2222-222222222302", "13101201610990102", "周静姝", "zhoujingshu@starlaw.cn", "PARTNER", "资本市场与金融部", 2900.00),
    ("22222222-2222-2222-2222-222222222303", "13101201710990103", "林致远", "linzhiyuan@starlaw.cn", "PARTNER", "知识产权与科创部", 2700.00),
    ("22222222-2222-2222-2222-222222222304", "13101201810990104", "赵思齐", "zhaosiqi@starlaw.cn", "SENIOR", "商事争议与并购部", 2200.00),
    ("22222222-2222-2222-2222-222222222305", "13101201810990105", "孙嘉禾", "sunjiahe@starlaw.cn", "SENIOR", "公司业务部", 2100.00),
    ("22222222-2222-2222-2222-222222222306", "13101201910990106", "吴承泽", "wuchengze@starlaw.cn", "SENIOR", "劳动与合规部", 2000.00),
    ("22222222-2222-2222-2222-222222222307", "13101201910990107", "郑婉清", "zhengwanqing@starlaw.cn", "SENIOR", "资本市场与金融部", 2150.00),
    ("22222222-2222-2222-2222-222222222308", "13101202010990108", "冯景行", "fengjingxing@starlaw.cn", "ASSOCIATE", "商事争议与并购部", 1600.00),
    ("22222222-2222-2222-2222-222222222309", "13101202110990109", "陆知行", "luzhixing@starlaw.cn", "ASSOCIATE", "知识产权与科创部", 1550.00),
    ("22222222-2222-2222-2222-222222222310", "13101202110990110", "许清晏", "xuqingyan@starlaw.cn", "ASSOCIATE", "公司业务部", 1500.00),
    ("22222222-2222-2222-2222-222222222311", "13101202210990111", "沈墨白", "shenmobai@starlaw.cn", "ASSOCIATE", "劳动与合规部", 1450.00),
    ("22222222-2222-2222-2222-222222222312", "13101202210990112", "苏瑾瑜", "sujinyu@starlaw.cn", "ASSOCIATE", "资本市场与金融部", 1500.00),
]

CITIES = [
    "上海", "北京", "深圳", "杭州", "苏州", "南京", "成都", "武汉",
    "广州", "宁波", "合肥", "无锡", "青岛", "西安", "重庆", "天津",
]
BRANDS = [
    "星耀", "恒泰", "华晟", "远景", "智汇", "领航", "天枢", "瑞丰",
    "锦程", "博远", "铭科", "嘉合", "启明", "中衡", "宏图", "新锐",
    "永昌", "盛达", "科锐", "聚力", "创智", "德邦", "金盾", "云帆",
    "海辰", "东岳", "清源", "明德", "卓越", "信达", "景泰", "瀚海",
    "凌云", "丰润", "睿智", "安泰", "骏业", "通达", "国泰", "长风",
]
INDUSTRIES = [
    ("智能装备", "智能科技有限公司"),
    ("集成电路", "半导体技术有限公司"),
    ("新能源", "新能源科技有限公司"),
    ("生物医药", "生物医药股份有限公司"),
    ("私募股权", "股权投资管理合伙企业"),
    ("精密制造", "精密制造有限公司"),
    ("云计算", "数据科技有限公司"),
    ("现代物流", "供应链管理有限公司"),
    ("新材料", "先进材料科技有限公司"),
    ("高端医疗", "医疗器械有限公司"),
    ("汽车电子", "汽车电子科技有限公司"),
    ("工业软件", "工业软件有限公司"),
]
SURNAMES = list("赵钱孙李周吴郑王冯陈褚卫蒋沈韩杨朱秦尤许何吕施张孔曹严华金魏陶姜")
GIVEN_NAMES = [
    "建国", "明哲", "宇轩", "思远", "文博", "嘉宁", "子墨", "浩然",
    "欣怡", "雨桐", "致远", "承安", "俊杰", "雪晴", "志强", "雅静",
]

# Near-duplicate company groups intentionally seeded for pg_trgm fuzzy search tests
TRGM_NEAR_DUPLICATES = [
    ("星耀智造科技有限公司", "智能装备"),
    ("星耀智能制造技术有限公司", "智能装备"),
    ("星耀智造(上海)科技有限公司", "智能装备"),
    ("上海星耀智能装备制造有限公司", "智能装备"),
    ("星耀科技智造股份有限公司", "智能装备"),
    ("恒泰新能源科技集团有限公司", "新能源"),
    ("恒泰新能源(苏州)有限公司", "新能源"),
    ("苏州恒泰新能源材料有限公司", "新能源"),
    ("恒泰新能科技股份有限公司", "新能源"),
    ("恒泰智慧能源科技有限公司", "新能源"),
    ("华晟集成电路设计有限公司", "集成电路"),
    ("华晟半导体集成电路有限公司", "集成电路"),
    ("深圳华晟集成电路科技有限公司", "集成电路"),
    ("华晟微电子集成科技有限公司", "集成电路"),
    ("华晟芯片科技有限公司", "集成电路"),
    ("远景精密自动化设备有限公司", "精密制造"),
    ("远景精密设备制造有限公司", "精密制造"),
    ("杭州远景精密机电有限公司", "精密制造"),
    ("远景智能精密制造有限公司", "精密制造"),
    ("远景工业精密科技有限公司", "精密制造"),
    ("云帆数据安全科技有限公司", "云计算"),
    ("云帆大数据技术有限公司", "云计算"),
    ("上海云帆数据智能有限公司", "云计算"),
    ("云帆云计算数据有限公司", "云计算"),
    ("云帆数字科技股份有限公司", "云计算"),
]

# Realistic Chinese legal clause templates aligned with L1 statutory clusters
CLAUSE_TEMPLATES = [
    "第{art}条（逾期交货与违约金条款）：若卖方{party_b}未能于{dt}前完成合同项下设备交付及调试，每逾期一日按合同总价款{amt}万元的0.08%支付违约金；逾期超过30日的，买方{party_a}有权主张合同总价款30%的违约金并要求赔偿可得利益损失。",
    "第{art}条（注册资本认缴与实缴承诺）：目标公司{party_a}全体股东确认，依据公司章程约定认缴出资额人民币{amt}万元，应自公司成立之日起五年内按期足额缴足；若公司不能清偿到期债务，债权人有权依法要求未届出资期限股东提前缴纳出资。",
    "第{art}条（股权转让与优先购买权）：股东{party_a}向股东以外的第三方{party_b}转让其所持目标公司股权的，应当将转让数量、价格{amt}万元、支付方式和期限书面通知其他股东，其他股东自接到书面通知之日起三十日内未答复的，视为放弃优先购买权。",
    "第{art}条（股东知情权与审计查阅）：投资方{party_a}作为目标公司股东，有权查阅、复制公司章程、股东名册、股东会会议记录、董事会决议、财务会计报告，并有权查阅公司会计账簿与原始会计凭证，相关查阅权限延伸至全资子公司。",
    "第{art}条（不可抗力与情势变更）：合同履行期间因地震、台风、洪水或政府重大政策调整等不可抗力事件致使{party_b}无法履行义务的，受影响方应在7日内书面通知对方；若原材料市场价格发生无法预见的重大变化导致继续履行显失公平，双方可重新协商变更或解除合同。",
    "第{art}条（定金罚则与违约救济）：买方{party_a}应于签约后5个工作日内向卖方{party_b}支付定金人民币{amt}万元（不超过主合同标的额百分之二十）。双方既约定违约金又约定定金的，一方违约时对方可选择适用违约金或者定金条款。",
    "第{art}条（不安抗辩权与履约担保）：先履行债务一方{party_a}有确切证据证明对方{party_b}经营状况严重恶化、转移财产抽逃资金或丧失商业信誉的，可以中止履行并通知对方提供适当担保；合理期限内未恢复履行能力且未提供担保的，守约方可以解除合同。",
    "第{art}条（格式条款提示说明义务）：本协议涉及免除或减轻{party_b}责任、限制{party_a}主要权利的格式条款，均已采用加粗显著方式提示对方注意；未履行提示或者说明义务致使对方没有注意或者理解与其有重大利害关系条款的，对方可主张该条款不成为合同内容。",
    "第{art}条（劳动合同签订与经济补偿）：用人单位{party_a}自用工之日起超过一个月不满一年未与劳动者订立书面劳动合同的，应依法支付二倍工资；协商解除或法定裁员的，按劳动者在本单位工作年限每满一年支付一个月工资标准支付经济补偿金。",
    "第{art}条（竞业限制与商业秘密保护）：负有保密义务的高级管理人员及核心技术人员离职后，在不超过二年的竞业限制期限内不得入职与{party_a}存在同业竞争关系的企业，用人单位应按月支付竞业限制经济补偿；违反竞业限制约定的应承担违约金人民币{amt}万元。",
    "第{art}条（诉讼时效与管辖权约定）：因本合同履行产生的争议，双方应友好协商解决；协商不成的，任一方可于知道或者应当知道权利受到损害之日起三年诉讼时效内向原告所在地人民法院提起诉讼，一审管辖权异议应在提交答辩状期间提出。",
    "第{art}条（上诉期限与诉前财产保全）：当事人不服地方人民法院第一审判决的，有权在判决书送达之日起十五日内向上一级人民法院提起上诉；不服裁定的上诉期限为十日。情况紧急的，利害关系人{party_a}可在提起诉讼前申请财产保全冻结账户，法院应在四十八小时内作出裁定。",
    "第{art}条（董事高管忠实勤勉义务与关联交易）：目标公司董事、监事及高级管理人员对{party_a}负有忠实义务和勤勉义务，不得利用职权谋取不正当利益，未经股东会或董事会决议不得开展关联交易或同业竞争，违背义务造成公司损失人民币{amt}万元的应承担赔偿责任。",
    "第{art}条（法人人格否认与连带清偿）：若控制股东{party_b}滥用公司法人独立地位与股东有限责任，通过关联公司财务混同、财产混同逃避债务人民币{amt}万元，严重损害债权人{party_a}利益的，各关联公司及股东应对公司债务承担连带清偿责任。",
    "第{art}条（产品质量责任与惩罚性赔偿）：卖方{party_b}交付的工业设备存在设计或制造缺陷造成买方{party_a}产线停工及人身财产损害的，生产者与销售者应承担无过错侵权赔偿责任；明知产品存在缺陷仍继续销售造成严重后果的，被侵权人有权请求惩罚性赔偿。",
    "第{art}条（数据安全合规与跨境传输）：合作双方在处理客户敏感信息及商业数据时，应当遵循合法正当必要原则并取得主体知情同意，落实脱敏加密与访问控制措施，未经安全评估不得将核心业务数据跨境传输至境外主体。",
]

CASE_TYPES = ["COMMERCIAL_LITIGATION", "M_AND_A", "LABOR", "IP", "CORPORATE_ADVISORY"]
CASE_STATUSES = ["ACTIVE", "ACTIVE", "ACTIVE", "CLOSED", "SUSPENDED", "DRAFT"]
RELATION_TYPES = ["PARENT_SUBSIDIARY", "ACTUAL_CONTROLLER", "AFFILIATE", "GUARANTOR"]
DOC_CATEGORIES = ["CONTRACT", "PLEADING", "EVIDENCE", "RULING", "MEMO"]
TIME_DESCS = [
    "审查主合同违约金与解除条款并出具修订批注",
    "整理证据清单、核验电子数据 SHA-256 完整性",
    "检索公司法新旧条文时态适用并起草法律意见书",
    "参加庭前证据交换与争议焦点归纳会议",
    "核查目标公司股权穿透图谱及关联担保风险",
    "起草财产保全申请书并对接法院立案庭",
    "审阅劳动合规手册及核心高管竞业限制协议",
    "准备一审答辩状、代理词与类案检索报告",
]


def _uid(prefix: str, idx: int) -> UUID:
    return UUID(f"{prefix}{idx:012d}")


def _ts_to_pg_usec(dt: datetime) -> int:
    delta = dt.astimezone(timezone.utc) - PG_EPOCH
    return (delta.days * 86400 + delta.seconds) * 1_000_000 + delta.microseconds


def _pack_bin_col(val: bytes | None) -> bytes:
    if val is None:
        return struct.pack(">i", -1)
    return struct.pack(">i", len(val)) + val


def connect_migrator(autocommit: bool = False) -> psycopg.Connection:
    return psycopg.connect(
        host=PG_HOST,
        port=PG_PORT,
        dbname=PG_DB,
        user=MIGRATOR_USER,
        password=MIGRATOR_PWD,
        autocommit=autocommit,
    )


def clean_scale_data(conn: psycopg.Connection) -> dict[str, int]:
    """Idempotently remove ONLY synthetic scale rows while preserving S001 golden demo data."""
    counts: dict[str, int] = {}
    with conn.transaction(), conn.cursor() as cur:
        cur.execute("DELETE FROM audit_trace_logs WHERE detail_json ? 'synthetic_scale'")
        counts["audit_trace_logs"] = cur.rowcount

        cur.execute("DELETE FROM invoice_allocations WHERE allocation_id::text LIKE 'a000000b-%'")
        counts["invoice_allocations"] = cur.rowcount

        # Temporarily bypass immutability trigger inside this maintenance tx to clean synthetic rows
        cur.execute("ALTER TABLE payment_ledger DISABLE TRIGGER trg_payment_ledger_immutable")
        try:
            cur.execute("DELETE FROM payment_ledger WHERE ledger_id::text LIKE 'a000000a-%'")
            counts["payment_ledger"] = cur.rowcount
        finally:
            cur.execute("ALTER TABLE payment_ledger ENABLE TRIGGER trg_payment_ledger_immutable")

        cur.execute("DELETE FROM fee_invoices WHERE invoice_id::text LIKE 'a0000009-%'")
        counts["fee_invoices"] = cur.rowcount

        cur.execute("DELETE FROM billing_agreements WHERE agreement_id::text LIKE 'a0000008-%'")
        counts["billing_agreements"] = cur.rowcount

        cur.execute("DELETE FROM time_entries WHERE entry_id::text LIKE 'a0000007-%'")
        counts["time_entries"] = cur.rowcount

        cur.execute("DELETE FROM document_chunks WHERE chunk_id::text LIKE 'a0000006-%'")
        counts["document_chunks"] = cur.rowcount

        cur.execute("DELETE FROM document_versions WHERE version_id::text LIKE 'a0000005-%'")
        counts["document_versions"] = cur.rowcount

        cur.execute("DELETE FROM documents WHERE doc_id::text LIKE 'a0000004-%'")
        counts["documents"] = cur.rowcount

        cur.execute("DELETE FROM cases WHERE case_id::text LIKE 'a0000003-%'")
        counts["cases"] = cur.rowcount

        cur.execute("DELETE FROM entity_relations WHERE relation_id::text LIKE 'a0000002-%'")
        counts["entity_relations"] = cur.rowcount

        cur.execute("DELETE FROM clients WHERE entity_id::text LIKE 'a0000001-%'")
        counts["clients"] = cur.rowcount

        cur.execute("DELETE FROM lawyers WHERE lawyer_id::text LIKE '22222222-2222-2222-2222-2222222223%'")
        counts["lawyers"] = cur.rowcount
    return counts


def _fetch_real_anchor_vectors(conn: psycopg.Connection) -> np.ndarray:
    """Load real 1024-dim L1 legal vectors from statute_versions + golden document_chunks."""
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT embedding::text FROM statute_versions
            UNION ALL
            SELECT embedding::text FROM document_chunks
            WHERE chunk_id::text LIKE '57777777-%'
            """
        )
        rows = cur.fetchall()
    if not rows:
        raise RuntimeError("No real L1 anchor vectors found. Run seed_statutes_l1.py first.")
    vecs = [np.fromstring(r[0].strip("[]"), sep=",", dtype=np.float32) for r in rows]
    mat = np.vstack(vecs)
    # Guarantee L2 unit norm
    norms = np.linalg.norm(mat, axis=1, keepdims=True)
    mat = mat / np.maximum(norms, 1e-12)
    return mat


def _build_clients_and_relations(
    n_clients: int,
    n_relations: int,
    rng: random.Random,
) -> tuple[list[tuple], list[tuple], list[dict[str, Any]]]:
    base_ts = datetime(2025, 1, 15, 9, 0, 0, tzinfo=CN_TZ)
    clients: list[tuple] = []
    client_names: list[str] = []

    for i in range(1, n_clients + 1):
        eid = _uid(PFX_CLIENT, i)
        ts = base_ts + timedelta(minutes=i * 90)
        if i <= len(TRGM_NEAR_DUPLICATES):
            legal_name, ind = TRGM_NEAR_DUPLICATES[i - 1]
            etype = "COMPANY"
        elif i <= int(n_clients * 0.90):
            city = CITIES[i % len(CITIES)]
            brand = BRANDS[(i // len(CITIES)) % len(BRANDS)]
            ind, suffix = INDUSTRIES[(i // (len(CITIES) * 2)) % len(INDUSTRIES)]
            seq_tag = "" if i <= len(CITIES) * len(BRANDS) else f"{(i // 640) + 1}期"
            legal_name = f"{city}{brand}{seq_tag}{suffix}"
            etype = "COMPANY"
        else:
            legal_name = f"{SURNAMES[i % len(SURNAMES)]}{GIVEN_NAMES[(i // 7) % len(GIVEN_NAMES)]}"
            ind = "自然人实控人"
            etype = "INDIVIDUAL"

        norm_name = (
            legal_name.replace(" ", "")
            .replace("(", "")
            .replace(")", "")
            .replace("（", "")
            .replace("）", "")
        )
        credit_code = f"9131SCALE{i:09d}" if etype == "COMPANY" else None
        clients.append((eid, FIRM_ID, etype, legal_name, norm_name, credit_code, ind, True, ts))
        client_names.append(legal_name)

    relations: list[tuple] = []
    seen_edges: set[tuple[int, int]] = set()
    rel_idx = 0
    cycle_groups: list[dict[str, Any]] = []

    def add_edge(u: int, v: int, rtype: str, ratio: Decimal | None) -> bool:
        nonlocal rel_idx
        if u == v or (u, v) in seen_edges or rel_idx >= n_relations:
            return False
        seen_edges.add((u, v))
        rel_idx += 1
        rid = _uid(PFX_RELATION, rel_idx)
        ts = base_ts + timedelta(minutes=rel_idx * 40)
        relations.append(
            (
                rid,
                FIRM_ID,
                _uid(PFX_CLIENT, u),
                _uid(PFX_CLIENT, v),
                rtype,
                ratio,
                date(2024, 1, 1) + timedelta(days=rel_idx % 500),
                None,
                ts,
            )
        )
        return True

    # 1. Inject 10 explicit cyclic shareholding loops (3-node and 4-node rings)
    #    starting at client indices 100..139 so WITH RECURSIVE cycle-safety can be benchmarked directly!
    num_cycles = min(10, max(1, n_clients // 50))
    for c_idx in range(num_cycles):
        ring_len = 3 if c_idx % 2 == 0 else 4
        start = 100 + c_idx * 4
        if start + ring_len > n_clients:
            break
        ring_nodes = list(range(start, start + ring_len))
        for pos in range(ring_len):
            u = ring_nodes[pos]
            v = ring_nodes[(pos + 1) % ring_len]
            add_edge(u, v, "AFFILIATE", Decimal("30.00"))
        cycle_groups.append(
            {
                "cycle_id": c_idx + 1,
                "entity_ids": [str(_uid(PFX_CLIENT, n)) for n in ring_nodes],
                "entity_names": [client_names[n - 1] for n in ring_nodes],
            }
        )

    # 2. Inject up to 200 deterministic 3-4 hop equity chains (starting at index 200)
    num_chains = min(200, max(5, (n_clients - 250) // 5))
    for ch in range(num_chains):
        base = 200 + ch * 5
        if base + 4 > n_clients:
            break
        add_edge(base, base + 1, "PARENT_SUBSIDIARY", Decimal("80.00"))
        add_edge(base + 1, base + 2, "PARENT_SUBSIDIARY", Decimal("65.00"))
        add_edge(base + 2, base + 3, "AFFILIATE", Decimal("40.00"))
        add_edge(base + 3, base + 4, "GUARANTOR", None)

    # 3. Fill remaining edges with scale-free corporate ownership / affiliate graph
    hub_count = max(10, n_clients // 10)
    while rel_idx < n_relations:
        # 40% edges attach to hub parent groups, 60% uniform corporate relations
        if rng.random() < 0.40:
            u = rng.randint(1, hub_count)
            v = rng.randint(1, n_clients)
        else:
            u = rng.randint(1, n_clients)
            v = rng.randint(1, n_clients)
        rtype = RELATION_TYPES[rel_idx % len(RELATION_TYPES)]
        ratio = Decimal(str(rng.choice([25, 33, 51, 60, 75, 85, 100]))) if rtype != "GUARANTOR" else None
        add_edge(u, v, rtype, ratio)

    return clients, relations, cycle_groups


def seed_scale_database(
    *,
    scale_factor: float = 1.0,
    reset_scale: bool = True,
    clean_only: bool = False,
) -> dict[str, Any]:
    total_t0 = time.perf_counter()
    timings: dict[str, float] = {}

    # Scale targets (at scale_factor=1.0: exact W5.1 & 03_海量数据构建与合成方案 targets!)
    n_clients = max(60, int(round(5_000 * scale_factor)))
    n_relations = max(120, int(round(12_000 * scale_factor)))
    n_cases = max(100, int(round(10_000 * scale_factor)))
    n_time_entries = max(500, int(round(50_000 * scale_factor)))
    n_agreements = n_cases  # 10,000
    n_invoices = max(150, int(round(15_000 * scale_factor)))
    n_chunks_per_case = 20
    n_chunks = n_cases * n_chunks_per_case  # 200,000 at scale=1.0
    n_audit_logs = max(5_000, int(round(500_000 * scale_factor)))

    # 1. Ensure L1 Golden Statutes & real embeddings are present
    t0 = time.perf_counter()
    l1_info = seed_l1_statutes(reembed_demo_chunks=True)
    timings["l1_statutes_sec"] = round(time.perf_counter() - t0, 2)

    with connect_migrator() as conn:
        if reset_scale or clean_only:
            t0 = time.perf_counter()
            removed = clean_scale_data(conn)
            timings["clean_prev_scale_sec"] = round(time.perf_counter() - t0, 2)
            print(f"[W5.1] Cleaned previous synthetic rows in {timings['clean_prev_scale_sec']}s: {sum(removed.values())} rows")
            if clean_only:
                with connect_migrator(autocommit=True) as aconn, aconn.cursor() as acur:
                    acur.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY mv_firm_kpi_summary;")
                return {"action": "clean_only", "removed": removed, "timings": timings}

        # Fetch real 1024-dim L1 anchor vectors
        anchor_vecs = _fetch_real_anchor_vectors(conn)
        n_anchors = anchor_vecs.shape[0]
        print(f"[W5.1] Loaded {n_anchors} real 1024-dim L1 anchor vectors for perturbed clustering.")

        # 2. Seed 12 synthetic scale lawyers
        rng = random.Random(20261208)
        np_rng = np.random.default_rng(20261208)
        lawyer_ids = [UUID(l[0]) for l in SCALE_LAWYERS]
        lawyer_rates = [Decimal(f"{l[6]:.2f}") for l in SCALE_LAWYERS]

        with conn.transaction(), conn.cursor() as cur:
            for lid, bar_no, full_name, email, role, dept, rate in SCALE_LAWYERS:
                cur.execute(
                    """
                    INSERT INTO lawyers (
                        lawyer_id, firm_id, bar_no, full_name, email, role, department, hourly_rate, password_hash
                    ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
                    ON CONFLICT (lawyer_id) DO NOTHING
                    """,
                    (lid, str(FIRM_ID), bar_no, full_name, email, role, dept, rate, DEMO_PASSWORD_HASH),
                )

        # 3. L2 Layer: 5,000 clients + 12,000 entity_relations via COPY
        t0 = time.perf_counter()
        clients, relations, cycle_groups = _build_clients_and_relations(n_clients, n_relations, rng)
        client_names = [c[3] for c in clients]

        with conn.transaction(), conn.cursor() as cur:
            with cur.copy(
                "COPY clients (entity_id, firm_id, entity_type, legal_name, normalized_name, credit_code, industry, is_active_client, created_at) FROM STDIN"
            ) as copy:
                for row in clients:
                    copy.write_row(row)
            with cur.copy(
                "COPY entity_relations (relation_id, firm_id, from_entity_id, to_entity_id, relation_type, equity_ratio, valid_from, valid_to, created_at) FROM STDIN"
            ) as copy:
                for row in relations:
                    copy.write_row(row)
        timings["l2_clients_relations_sec"] = round(time.perf_counter() - t0, 2)
        print(f"[W5.1] Loaded {n_clients:,} clients & {n_relations:,} entity_relations in {timings['l2_clients_relations_sec']}s")

        # 4. L2 Layer: 10,000 cases + case_members + 50,000 time_entries + 10,000 agreements + 15,000 invoices + 15,000 ledger/allocations
        t0 = time.perf_counter()
        case_base_ts = datetime(2025, 1, 1, 9, 0, 0, tzinfo=CN_TZ)
        case_lead_map: list[int] = []  # lawyer index 0..11 per case
        case_parties: list[tuple[str, str]] = []

        with conn.transaction(), conn.cursor() as cur:
            with cur.copy(
                "COPY cases (case_id, firm_id, case_no, title, case_type, client_entity_id, opponent_entity_id, lead_lawyer_id, is_confidential, status, opened_at, closed_at) FROM STDIN"
            ) as copy:
                for i in range(1, n_cases + 1):
                    cid = _uid(PFX_CASE, i)
                    c_idx = ((i - 1) % n_clients) + 1
                    o_idx = ((i * 7 + 13) % n_clients) + 1
                    if o_idx == c_idx:
                        o_idx = (c_idx % n_clients) + 1
                    l_idx = (i - 1) % len(lawyer_ids)
                    case_lead_map.append(l_idx)
                    cname = client_names[c_idx - 1]
                    oname = client_names[o_idx - 1]
                    case_parties.append((cname, oname))
                    ctype = CASE_TYPES[i % len(CASE_TYPES)]
                    status = CASE_STATUSES[i % len(CASE_STATUSES)]
                    is_conf = (i % 10 == 0)  # 10% confidential cases
                    opened = case_base_ts + timedelta(minutes=i * 68)  # lands in 2025-01 .. 2026-04
                    closed = opened + timedelta(days=95) if status == "CLOSED" else None
                    year = opened.year
                    case_no = f"LX-SCALE-{year}-{i:05d}"
                    title = f"{cname[:10]}与{oname[:10]}商事专项案#{i:05d}"
                    copy.write_row(
                        (
                            cid,
                            FIRM_ID,
                            case_no,
                            title,
                            ctype,
                            _uid(PFX_CLIENT, c_idx),
                            _uid(PFX_CLIENT, o_idx),
                            lawyer_ids[l_idx],
                            is_conf,
                            status,
                            opened,
                            closed,
                        )
                    )

            with cur.copy(
                "COPY case_members (case_id, lawyer_id, firm_id, member_role, can_view_finance, granted_at) FROM STDIN"
            ) as copy:
                for i in range(1, n_cases + 1):
                    l_idx = case_lead_map[i - 1]
                    opened = case_base_ts + timedelta(minutes=i * 68)
                    copy.write_row(
                        (_uid(PFX_CASE, i), lawyer_ids[l_idx], FIRM_ID, "LEAD", True, opened)
                    )

            # 50,000 time_entries
            te_statuses = ("APPROVED", "BILLED", "BILLED", "APPROVED", "SUBMITTED")
            with cur.copy(
                "COPY time_entries (entry_id, firm_id, case_id, lawyer_id, work_date, billable_hours, rate_snapshot, description, approval_status, source_proposal_id, created_at) FROM STDIN"
            ) as copy:
                for j in range(1, n_time_entries + 1):
                    case_num = ((j - 1) % n_cases) + 1
                    l_idx = case_lead_map[case_num - 1]
                    wdate = date(2025, 1, 5) + timedelta(days=(j * 3) % 680)
                    hours = Decimal(f"{((j % 16) + 1) * 0.5:.2f}")
                    # Historical rate snapshot variation (-10% in 2025, current in 2026)
                    base_rate = lawyer_rates[l_idx]
                    snap_rate = (base_rate * Decimal("0.90")).quantize(Decimal("0.01")) if wdate.year == 2025 else base_rate
                    desc = TIME_DESCS[j % len(TIME_DESCS)]
                    st = te_statuses[j % len(te_statuses)]
                    ts = datetime(wdate.year, wdate.month, wdate.day, 17, 30, 0, tzinfo=CN_TZ)
                    copy.write_row(
                        (_uid(PFX_TIME, j), FIRM_ID, _uid(PFX_CASE, case_num), lawyer_ids[l_idx], wdate, hours, snap_rate, desc, st, None, ts)
                    )

            # 10,000 billing_agreements
            billing_modes = ("FIXED_STAGE", "HOURLY", "CONTINGENCY")
            with cur.copy(
                "COPY billing_agreements (agreement_id, firm_id, case_id, billing_mode, contract_amount, terms_json, signed_at, created_at) FROM STDIN"
            ) as copy:
                for i in range(1, n_agreements + 1):
                    amt = Decimal(str(50_000 + (i % 25) * 15_000))
                    signed = date(2025, 1, 1) + timedelta(days=i % 650)
                    ts = datetime(signed.year, signed.month, signed.day, 10, 0, 0, tzinfo=CN_TZ)
                    copy.write_row(
                        (
                            _uid(PFX_AGREEMENT, i),
                            FIRM_ID,
                            _uid(PFX_CASE, i),
                            billing_modes[i % 3],
                            amt,
                            '{"synthetic_scale":true}',
                            signed,
                            ts,
                        )
                    )

            # 15,000 fee_invoices + 15,000 payment_ledger (13,500 RECEIPT + 1,500 REVERSAL_RED_INK) + 15,000 invoice_allocations
            n_full = int(n_invoices * 8 / 15)          # 8,000 PAID
            n_partial = int(n_invoices * 4 / 15)       # 4,000 PARTIAL_PAID
            n_reversed = int(n_invoices * 1.5 / 15)    # 1,500 PAID -> REVERSED -> ISSUED
            # Remaining ~1,500 ISSUED unpaid

            ledger_rows: list[tuple] = []
            alloc_rows: list[tuple] = []
            ledger_seq = 0
            alloc_seq = 0

            with cur.copy(
                "COPY fee_invoices (invoice_id, firm_id, case_id, agreement_id, invoice_no, total_amount, paid_amount, status, due_date, issued_at) FROM STDIN"
            ) as copy:
                for k in range(1, n_invoices + 1):
                    inv_id = _uid(PFX_INVOICE, k)
                    case_num = ((k - 1) % n_cases) + 1
                    cid = _uid(PFX_CASE, case_num)
                    aid = _uid(PFX_AGREEMENT, case_num)
                    l_idx = case_lead_map[case_num - 1]
                    total_amt = Decimal(str(20_000 + (k % 28) * 10_000)).quantize(Decimal("0.01"))
                    issued_dt = datetime(2025, 2, 1, 11, 0, 0, tzinfo=CN_TZ) + timedelta(minutes=k * 60)
                    due = (issued_dt + timedelta(days=30)).date()

                    if k <= n_full:
                        paid_amt = total_amt
                        inv_status = "PAID"
                        ledger_seq += 1
                        lid = _uid(PFX_LEDGER, ledger_seq)
                        ledger_rows.append(
                            (lid, FIRM_ID, cid, f"IDEM-SCALE-{ledger_seq:06d}", "RECEIPT", total_amt, None, "全额回款核销", lawyer_ids[l_idx], issued_dt + timedelta(days=10))
                        )
                        alloc_seq += 1
                        alloc_rows.append((_uid(PFX_ALLOC, alloc_seq), lid, inv_id, total_amt, issued_dt + timedelta(days=10)))
                    elif k <= n_full + n_partial:
                        paid_amt = (total_amt * Decimal("0.50")).quantize(Decimal("0.01"))
                        inv_status = "PARTIAL_PAID"
                        ledger_seq += 1
                        lid = _uid(PFX_LEDGER, ledger_seq)
                        ledger_rows.append(
                            (lid, FIRM_ID, cid, f"IDEM-SCALE-{ledger_seq:06d}", "RECEIPT", paid_amt, None, "首期50%回款核销", lawyer_ids[l_idx], issued_dt + timedelta(days=12))
                        )
                        alloc_seq += 1
                        alloc_rows.append((_uid(PFX_ALLOC, alloc_seq), lid, inv_id, paid_amt, issued_dt + timedelta(days=12)))
                    elif k <= n_full + n_partial + n_reversed:
                        # Receipt + Red-Ink Reversal -> net paid_amount == 0.00!
                        paid_amt = Decimal("0.00")
                        inv_status = "ISSUED"
                        orig_amt = (total_amt * Decimal("0.50")).quantize(Decimal("0.01"))
                        ledger_seq += 1
                        orig_lid = _uid(PFX_LEDGER, ledger_seq)
                        ledger_rows.append(
                            (orig_lid, FIRM_ID, cid, f"IDEM-SCALE-{ledger_seq:06d}", "RECEIPT", orig_amt, None, "入账待核对", lawyer_ids[l_idx], issued_dt + timedelta(days=5))
                        )
                        alloc_seq += 1
                        alloc_rows.append((_uid(PFX_ALLOC, alloc_seq), orig_lid, inv_id, orig_amt, issued_dt + timedelta(days=5)))

                        ledger_seq += 1
                        rev_lid = _uid(PFX_LEDGER, ledger_seq)
                        ledger_rows.append(
                            (rev_lid, FIRM_ID, cid, f"IDEM-SCALE-{ledger_seq:06d}", "REVERSAL_RED_INK", -orig_amt, orig_lid, "财务错账红冲冲正", lawyer_ids[l_idx], issued_dt + timedelta(days=6))
                        )
                        alloc_seq += 1
                        alloc_rows.append((_uid(PFX_ALLOC, alloc_seq), rev_lid, inv_id, -orig_amt, issued_dt + timedelta(days=6)))
                    else:
                        paid_amt = Decimal("0.00")
                        inv_status = "ISSUED"

                    copy.write_row((inv_id, FIRM_ID, cid, aid, f"INV-SCALE-{k:06d}", total_amt, paid_amt, inv_status, due, issued_dt))

            with cur.copy(
                "COPY payment_ledger (ledger_id, firm_id, case_id, idempotency_key, entry_type, amount, ref_ledger_id, remark, operator_id, received_at) FROM STDIN"
            ) as copy:
                for row in ledger_rows:
                    copy.write_row(row)

            with cur.copy(
                "COPY invoice_allocations (allocation_id, ledger_id, invoice_id, allocated_amount, allocated_at) FROM STDIN"
            ) as copy:
                for row in alloc_rows:
                    copy.write_row(row)

        timings["l2_cases_finance_sec"] = round(time.perf_counter() - t0, 2)
        print(
            f"[W5.1] Loaded {n_cases:,} cases, {n_time_entries:,} time_entries, "
            f"{n_invoices:,} invoices, {len(ledger_rows):,} payment_ledger in {timings['l2_cases_finance_sec']}s"
        )

        # 5. L3 Layer: 10,000 documents + 10,000 document_versions + 200,000 document_chunks (BINARY COPY + post-load HNSW/GIN)
        t0 = time.perf_counter()
        with conn.transaction(), conn.cursor() as cur:
            with cur.copy(
                "COPY documents (doc_id, firm_id, case_id, doc_category, title, current_version_no, created_by, created_at) FROM STDIN"
            ) as copy:
                for i in range(1, n_cases + 1):
                    l_idx = case_lead_map[i - 1]
                    ts = case_base_ts + timedelta(minutes=i * 68 + 15)
                    copy.write_row(
                        (
                            _uid(PFX_DOC, i),
                            FIRM_ID,
                            _uid(PFX_CASE, i),
                            DOC_CATEGORIES[i % len(DOC_CATEGORIES)],
                            f"案卷主文书_{i:05d}.pdf",
                            1,
                            lawyer_ids[l_idx],
                            ts,
                        )
                    )

            with cur.copy(
                "COPY document_versions (version_id, firm_id, case_id, doc_id, version_no, file_name, storage_uri, sha256_hash, index_status, uploaded_by, created_at) FROM STDIN"
            ) as copy:
                for i in range(1, n_cases + 1):
                    l_idx = case_lead_map[i - 1]
                    ts = case_base_ts + timedelta(minutes=i * 68 + 20)
                    sha = hashlib.sha256(f"scale-doc-v1-{i}".encode("utf-8")).hexdigest()
                    copy.write_row(
                        (
                            _uid(PFX_VERSION, i),
                            FIRM_ID,
                            _uid(PFX_CASE, i),
                            _uid(PFX_DOC, i),
                            1,
                            f"scale_dossier_{i:05d}_v1.pdf",
                            f"local://scale/case_{i:05d}/v1.pdf",
                            sha,
                            "INDEXED",
                            lawyer_ids[l_idx],
                            ts,
                        )
                    )
        timings["l3_docs_versions_sec"] = round(time.perf_counter() - t0, 2)

        # Pre-tokenize legal clause templates ONCE via jieba for fast Chinese FTS population
        tpl_preseg: list[tuple[str, str]] = []
        for tpl in CLAUSE_TEMPLATES:
            sample = tpl.format(art="十", party_a="甲方企业", party_b="乙方企业", dt="2026-06-30", amt="500")
            toks = [w.strip() for w in jieba.cut(sample) if w.strip() and len(w.strip()) >= 2]
            tpl_preseg.append((tpl, " ".join(toks)))

        # Zipf anchor sampling weights (mimics real legal clause frequency distribution)
        ranks = np.arange(1, n_anchors + 1, dtype=np.float64)
        zipf_probs = (1.0 / np.power(ranks, 0.75))
        zipf_probs /= zipf_probs.sum()

        # Drop heavy indexes on document_chunks BEFORE 200k bulk load ("load first, build HNSW after")
        t_drop = time.perf_counter()
        with conn.transaction(), conn.cursor() as cur:
            cur.execute("DROP INDEX IF EXISTS idx_chunks_embedding_hnsw")
            cur.execute("DROP INDEX IF EXISTS idx_chunks_tsv_gin")
            cur.execute("DROP INDEX IF EXISTS idx_chunks_raw_trgm")
        timings["l3_drop_indexes_sec"] = round(time.perf_counter() - t_drop, 2)

        # Stream 200,000 document_chunks via PostgreSQL BINARY COPY
        t_copy = time.perf_counter()
        firm_bytes = FIRM_ID.bytes
        true_byte = b"\x01"
        vec_hdr = struct.pack(">HH", 1024, 0)
        col_count_hdr = struct.pack(">H", 13)
        pg_bin_header = b"PGCOPY\n\xff\r\n\x00" + struct.pack(">II", 0, 0)
        pg_bin_trailer = struct.pack(">h", -1)

        batch_cases = 250  # 250 cases * 20 chunks = 5,000 chunks per vectorized batch
        chunk_seq = 0
        with conn.transaction(), conn.cursor() as cur:
            copy_sql = (
                "COPY document_chunks ("
                "chunk_id, firm_id, case_id, doc_id, version_id, "
                "is_latest_version, page_no, para_index, raw_content, "
                "segmented_text, embedding, metadata, created_at"
                ") FROM STDIN (FORMAT BINARY)"
            )
            with cur.copy(copy_sql) as copy:
                copy.write(pg_bin_header)
                for c_start in range(1, n_cases + 1, batch_cases):
                    c_end = min(n_cases, c_start + batch_cases - 1)
                    b_cases = c_end - c_start + 1
                    b_chunks = b_cases * n_chunks_per_case

                    # Vectorized Perturbed Real Embeddings:
                    # v_hat = normalize(anchor[idx] + N(0, sigma^2 I)), sigma ~ U[0.02, 0.08]
                    a_idx = np_rng.choice(n_anchors, size=b_chunks, p=zipf_probs)
                    base_vecs = anchor_vecs[a_idx]
                    # 20% multi-topic blend with a secondary legal anchor
                    blend_mask = np_rng.random(b_chunks) < 0.20
                    if np.any(blend_mask):
                        sec_idx = np_rng.choice(n_anchors, size=int(blend_mask.sum()), p=zipf_probs)
                        base_vecs = base_vecs.copy()
                        base_vecs[blend_mask] = 0.78 * base_vecs[blend_mask] + 0.22 * anchor_vecs[sec_idx]

                    sigmas = np_rng.uniform(0.02, 0.08, size=(b_chunks, 1)).astype(np.float32)
                    noise = np_rng.standard_normal(size=(b_chunks, 1024), dtype=np.float32) * sigmas
                    perturbed = base_vecs + noise
                    norms = np.linalg.norm(perturbed, axis=1, keepdims=True)
                    perturbed /= np.maximum(norms, 1e-12)
                    # Convert entire batch to big-endian float32 once in C speed!
                    be_vecs = np.ascontiguousarray(perturbed, dtype=">f4")
                    vec_mem = memoryview(be_vecs.reshape(b_chunks, 1024)).cast("B")

                    out_buf = bytearray()
                    local_pos = 0
                    for case_i in range(c_start, c_end + 1):
                        cid_b = _uid(PFX_CASE, case_i).bytes
                        did_b = _uid(PFX_DOC, case_i).bytes
                        vid_b = _uid(PFX_VERSION, case_i).bytes
                        party_a, party_b = case_parties[case_i - 1]
                        base_dt = case_base_ts + timedelta(minutes=case_i * 68 + 25)
                        ts_bytes = struct.pack(">q", _ts_to_pg_usec(base_dt))

                        for k in range(n_chunks_per_case):
                            chunk_seq += 1
                            ch_b = _uid(PFX_CHUNK, chunk_seq).bytes
                            page_no = (k // 4) + 1
                            para_idx = (k % 4) + 1
                            tpl_i = (case_i + k) % len(tpl_preseg)
                            tpl_str, base_seg = tpl_preseg[tpl_i]
                            amt_w = 50 + ((case_i * 7 + k * 13) % 950)
                            raw_txt = tpl_str.format(
                                art=k + 1,
                                party_a=party_a[:12],
                                party_b=party_b[:12],
                                dt=f"2026-{(k % 12) + 1:02d}-15",
                                amt=amt_w,
                            ).encode("utf-8")
                            seg_txt = f"{base_seg} {party_a[:8]} {party_b[:8]} 第{k+1}条 {amt_w}万元".encode("utf-8")
                            meta_b = b"\x01" + f'{{"synthetic_scale":true,"anchor":{int(a_idx[local_pos])}}}'.encode("utf-8")

                            v_off = local_pos * 4096
                            v_payload = vec_hdr + vec_mem[v_off : v_off + 4096].tobytes()

                            out_buf += col_count_hdr
                            out_buf += _pack_bin_col(ch_b)
                            out_buf += _pack_bin_col(firm_bytes)
                            out_buf += _pack_bin_col(cid_b)
                            out_buf += _pack_bin_col(did_b)
                            out_buf += _pack_bin_col(vid_b)
                            out_buf += _pack_bin_col(true_byte)
                            out_buf += _pack_bin_col(struct.pack(">i", page_no))
                            out_buf += _pack_bin_col(struct.pack(">i", para_idx))
                            out_buf += _pack_bin_col(raw_txt)
                            out_buf += _pack_bin_col(seg_txt)
                            out_buf += _pack_bin_col(v_payload)
                            out_buf += _pack_bin_col(meta_b)
                            out_buf += _pack_bin_col(ts_bytes)
                            local_pos += 1

                    copy.write(out_buf)
                    if chunk_seq % 40_000 == 0 or chunk_seq == n_chunks:
                        elapsed = time.perf_counter() - t_copy
                        print(f"[W5.1]   BINARY COPY document_chunks: {chunk_seq:,}/{n_chunks:,} ({elapsed:.1f}s)")
                copy.write(pg_bin_trailer)

        timings["l3_chunks_binary_copy_sec"] = round(time.perf_counter() - t_copy, 2)
        print(f"[W5.1] Streamed {n_chunks:,} 1024-dim vectors via BINARY COPY in {timings['l3_chunks_binary_copy_sec']}s")

        # Rebuild GIN + Trigram + HNSW indexes AFTER bulk load with tuned maintenance_work_mem
        with conn.transaction(), conn.cursor() as cur:
            cur.execute("SET LOCAL maintenance_work_mem = '1GB'")
            cur.execute("SET LOCAL max_parallel_maintenance_workers = 4")

            t_gin = time.perf_counter()
            cur.execute("CREATE INDEX idx_chunks_tsv_gin ON document_chunks USING gin (segmented_tsv)")
            timings["l3_build_gin_tsv_sec"] = round(time.perf_counter() - t_gin, 2)
            print(f"[W5.1] Built idx_chunks_tsv_gin in {timings['l3_build_gin_tsv_sec']}s")

            t_trgm = time.perf_counter()
            cur.execute("CREATE INDEX idx_chunks_raw_trgm ON document_chunks USING gin (raw_content gin_trgm_ops)")
            timings["l3_build_gin_trgm_sec"] = round(time.perf_counter() - t_trgm, 2)
            print(f"[W5.1] Built idx_chunks_raw_trgm in {timings['l3_build_gin_trgm_sec']}s")

            t_hnsw = time.perf_counter()
            cur.execute(
                """
                CREATE INDEX idx_chunks_embedding_hnsw
                    ON document_chunks USING hnsw (embedding vector_cosine_ops)
                    WITH (m = 16, ef_construction = 64)
                """
            )
            timings["l3_build_hnsw_sec"] = round(time.perf_counter() - t_hnsw, 2)
            print(f"[W5.1] Built idx_chunks_embedding_hnsw (m=16, ef_construction=64) in {timings['l3_build_hnsw_sec']}s")

        # 6. L3 Layer: 500,000 partitioned audit_trace_logs across 12 months (2026-01..2026-12) in-DB
        t_aud = time.perf_counter()
        lawyer_uuid_arr = [str(l) for l in lawyer_ids]
        with conn.transaction(), conn.cursor() as cur:
            cur.execute(
                """
                INSERT INTO audit_trace_logs (
                    created_at, firm_id, lawyer_id, event_category,
                    sql_or_action, latency_ms, token_in, token_out, cache_hit, detail_json
                )
                SELECT
                    -- Uniformly spread across 2026-01-01 .. 2026-12-07 23:59:59+08 (all 12 monthly partitions!)
                    TIMESTAMPTZ '2026-01-01 00:00:00+08'
                        + ((g::double precision / %s::double precision) * INTERVAL '340 days 23 hours 59 minutes'),
                    %s::uuid,
                    (%s::uuid[])[1 + (g %% %s)],
                    (ARRAY[
                        'AI_RAG_TRACE', 'AI_RAG_TRACE', 'AI_RAG_TRACE',
                        'CONFLICT_CHECK', 'FINANCE_POST', 'HITL_APPROVAL',
                        'OUTBOX_INGEST', 'SECURITY_RLS_BLOCK'
                    ])[1 + (g %% 8)],
                    (ARRAY[
                        'hybrid_legal_search', 'redis_semantic_cache', 'rag_stream_chat',
                        'sp_check_and_create_case_conflict_safe', 'sp_allocate_payment',
                        'approve_hitl_proposal', 'doc_ingest_worker_batch', 'rls_chinese_wall_guard'
                    ])[1 + (g %% 8)],
                    ROUND((CASE WHEN (g %% 8) = 1 THEN (0.4 + (g %% 15) * 0.1) ELSE (4.5 + (g %% 180) * 0.7) END)::numeric, 2),
                    CASE WHEN (g %% 8) IN (0, 2) THEN 420 + (g %% 500) ELSE 0 END,
                    CASE WHEN (g %% 8) IN (0, 2) THEN 180 + (g %% 320) ELSE 0 END,
                    ((g %% 8) = 1),
                    '{"synthetic_scale":true}'::jsonb
                FROM generate_series(1, %s) AS g
                """,
                (n_audit_logs, str(FIRM_ID), lawyer_uuid_arr, len(lawyer_uuid_arr), n_audit_logs),
            )
        timings["l3_audit_500k_sec"] = round(time.perf_counter() - t_aud, 2)
        print(f"[W5.1] Generated {n_audit_logs:,} 12-month partitioned audit_trace_logs in {timings['l3_audit_500k_sec']}s")

    # 7. VACUUM ANALYZE & lock-free CONCURRENTLY refresh of mv_firm_kpi_summary
    with connect_migrator(autocommit=True) as aconn, aconn.cursor() as acur:
        t_vac = time.perf_counter()
        for tbl in (
            "clients", "entity_relations", "cases", "case_members",
            "documents", "document_versions", "document_chunks",
            "time_entries", "billing_agreements", "fee_invoices",
            "payment_ledger", "invoice_allocations", "audit_trace_logs",
        ):
            acur.execute(f"VACUUM ANALYZE {tbl};")
        timings["vacuum_analyze_sec"] = round(time.perf_counter() - t_vac, 2)

        t_mv = time.perf_counter()
        acur.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY mv_firm_kpi_summary;")
        timings["refresh_mv_concurrently_sec"] = round(time.perf_counter() - t_mv, 2)

        # Collect exact row counts, partition distribution, and accounting conservation check
        table_counts: dict[str, int] = {}
        for tbl in (
            "lawyers", "clients", "entity_relations", "cases", "case_members",
            "documents", "document_versions", "document_chunks", "statute_versions",
            "time_entries", "billing_agreements", "fee_invoices",
            "payment_ledger", "invoice_allocations", "audit_trace_logs",
        ):
            acur.execute(f"SELECT count(*) FROM {tbl}")
            table_counts[tbl] = int(acur.fetchone()[0])

        acur.execute(
            """
            SELECT count(*)
            FROM fee_invoices fi
            LEFT JOIN (
                SELECT invoice_id, COALESCE(SUM(allocated_amount), 0) AS alloc_sum
                FROM invoice_allocations
                GROUP BY invoice_id
            ) a USING (invoice_id)
            WHERE fi.paid_amount <> COALESCE(a.alloc_sum, 0)
            """
        )
        accounting_mismatch = int(acur.fetchone()[0])

        acur.execute(
            """
            SELECT c.relname, c.reltuples::bigint
            FROM pg_inherits i
            JOIN pg_class c ON c.oid = i.inhrelid
            WHERE i.inhparent = 'audit_trace_logs'::regclass
            ORDER BY c.relname
            """
        )
        partition_counts = {r[0]: int(r[1]) for r in acur.fetchall()}

        acur.execute(
            """
            SELECT indexrelname, pg_size_pretty(pg_relation_size(indexrelid)), pg_relation_size(indexrelid)
            FROM pg_stat_user_indexes
            WHERE relname = 'document_chunks'
            ORDER BY pg_relation_size(indexrelid) DESC
            """
        )
        chunk_index_sizes = [
            {"index": r[0], "size_pretty": r[1], "size_bytes": int(r[2])}
            for r in acur.fetchall()
        ]

    timings["total_sec"] = round(time.perf_counter() - total_t0, 2)
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "scale_factor": scale_factor,
        "l1_corpus_info": l1_info,
        "anchor_vector_count": int(n_anchors),
        "cycle_groups": cycle_groups,
        "table_counts": table_counts,
        "accounting_conservation_mismatches": accounting_mismatch,
        "audit_partition_estimates": partition_counts,
        "document_chunks_indexes": chunk_index_sizes,
        "timings_sec": timings,
    }

    out_path = REPO_ROOT / "benchmarks" / "results" / "seed_scale_summary.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n=== LexVault Sprint 5 Scale Seeding Complete ===")
    print(f"Total elapsed: {timings['total_sec']}s | Accounting mismatches: {accounting_mismatch}")
    for k, v in table_counts.items():
        print(f"  {k:<20}: {v:>10,}")
    print(f"Summary saved to: {out_path}")
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="LexVault Sprint 5 Three-Tier Scale Data Builder")
    parser.add_argument("--scale-factor", type=float, default=1.0, help="1.0 = full 10k cases / 200k vectors / 500k audit logs")
    parser.add_argument("--no-reset", action="store_true", help="Do not delete existing synthetic rows first")
    parser.add_argument("--clean-only", action="store_true", help="Only delete synthetic rows and preserve S001 golden demo data")
    args = parser.parse_args()

    seed_scale_database(
        scale_factor=args.scale_factor,
        reset_scale=not args.no_reset,
        clean_only=args.clean_only,
    )


if __name__ == "__main__":
    main()
