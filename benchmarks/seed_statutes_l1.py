#!/usr/bin/env python3
"""
LexVault L1 Golden Public Statutes Seeder (Temporal Multi-Version Legal Corpus)

Idempotently loads curated public Chinese statutory articles across 4 enterprise laws:
  1. 中华人民共和国公司法 (2018 修正版 vs 2023 修订版 — Temporal RAG pairs)
  2. 中华人民共和国民法典 (合同编 / 总则编 / 侵权责任编)
  3. 中华人民共和国劳动合同法
  4. 中华人民共和国民事诉讼法

Uses `lexvault_migrator` ONLY for corpus maintenance, embeds all statutes and demo
document_chunks with the active 1024-dim EmbeddingProvider, and preserves all S001 UUIDs.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

import psycopg

REPO_ROOT = Path(__file__).resolve().parents[1]
AI_SERVICE_DIR = REPO_ROOT / "services" / "ai-python"
if str(AI_SERVICE_DIR) not in sys.path:
    sys.path.insert(0, str(AI_SERVICE_DIR))

from app.config import get_settings
from app.db import format_pgvector
from app.providers.embedding import get_embedding_provider
from app.providers.tokenizer import segment_for_index

STATUTE_COMPANY = "66666666-6666-6666-6666-666666666601"
STATUTE_CIVIL = "66666666-6666-6666-6666-666666666602"
STATUTE_PROC = "66666666-6666-6666-6666-666666666603"
STATUTE_LABOR = "66666666-6666-6666-6666-666666666604"

STATUTES_MASTER = [
    (STATUTE_COMPANY, "中华人民共和国公司法", "CN-LAW-COMPANY", "CORPORATE", "全国人民代表大会常务委员会"),
    (STATUTE_CIVIL, "中华人民共和国民法典", "CN-LAW-CIVILCODE", "CIVIL", "全国人民代表大会"),
    (STATUTE_PROC, "中华人民共和国民事诉讼法", "CN-LAW-CIVILPROC", "PROCEDURE", "全国人民代表大会常务委员会"),
    (STATUTE_LABOR, "中华人民共和国劳动合同法", "CN-LAW-LABOR", "LABOR", "全国人民代表大会常务委员会"),
]

# Deterministic UUIDs for reproducible L4 60-question benchmark ground truth
# (First 5 IDs match S001__demo_and_statutes.sql exactly!)
STATUTE_VERSIONS: list[tuple[str, str, str, str, str, bool, str]] = [
    # --- 公司法（2018 修正版 vs 2023 修订版 时态对照） ---
    (
        "67777777-7777-7777-7777-777777777701",
        STATUTE_COMPANY,
        "2018修正版",
        "第二十八条",
        "[2018-10-26, 2024-07-01)",
        True,
        "有限责任公司注册资本实行认缴制，股东应当按期足额缴纳公司章程中规定的各自所认缴的出资额（2018版未设定统一5年认缴期限）。",
    ),
    (
        "67777777-7777-7777-7777-777777777702",
        STATUTE_COMPANY,
        "2023修订版",
        "第四十七条",
        "[2024-07-01, infinity)",
        False,
        "有限责任公司的注册资本为在公司登记机关登记的全体股东认缴的出资额。全体股东认缴的出资额由股东按照公司章程的规定自公司成立之日起五年内缴足。",
    ),
    (
        "67777777-7777-7777-7777-777777777710",
        STATUTE_COMPANY,
        "2018修正版",
        "第七十一条",
        "[2018-10-26, 2024-07-01)",
        True,
        "股东向股东以外的人转让股权，应当经其他股东过半数同意。经股东同意转让的股权，在同等条件下，其他股东有优先购买权。",
    ),
    (
        "67777777-7777-7777-7777-777777777711",
        STATUTE_COMPANY,
        "2023修订版",
        "第八十四条",
        "[2024-07-01, infinity)",
        False,
        "股东向股东以外的人转让股权的，应当将股权转让的数量、价格、支付方式和期限等事项书面通知其他股东，其他股东在同等条件下有优先购买权（2023新法取消其他股东过半数同意前置程序）。股东自接到书面通知之日起三十日内未答复的，视为放弃优先购买权。",
    ),
    (
        "67777777-7777-7777-7777-777777777712",
        STATUTE_COMPANY,
        "2018修正版",
        "第三十三条",
        "[2018-10-26, 2024-07-01)",
        True,
        "股东有权查阅、复制公司章程、股东会会议记录、董事会会议决议、监事会会议决议和财务会计报告。股东可以要求查阅公司会计账簿（2018版未明文规定可直接查阅原始会计凭证）。",
    ),
    (
        "67777777-7777-7777-7777-777777777713",
        STATUTE_COMPANY,
        "2023修订版",
        "第五十七条",
        "[2024-07-01, infinity)",
        False,
        "股东有权查阅、复制公司章程、股东名册、股东会会议记录、董事会会议决议、监事会会议决议和财务会计报告。股东可以要求查阅公司会计账簿、会计凭证，并可委托会计师事务所、律师事务所等中介机构进行，且股东知情权延伸至全资子公司。",
    ),
    (
        "67777777-7777-7777-7777-777777777714",
        STATUTE_COMPANY,
        "2023修订版",
        "第五十四条",
        "[2024-07-01, infinity)",
        False,
        "公司不能清偿到期债务的，公司或者已到期债权的债权人有权要求已认缴出资但未届出资期限的股东提前缴纳出资（注册资本出资加速到期规则）。",
    ),
    (
        "67777777-7777-7777-7777-777777777715",
        STATUTE_COMPANY,
        "2023修订版",
        "第二十三条",
        "[2024-07-01, infinity)",
        False,
        "公司股东滥用公司法人独立地位和股东有限责任，逃避债务，严重损害公司债权人利益的，应当对公司债务承担连带责任。股东利用其控制的两个以上公司实施前款规定行为的，各公司应当对任一公司的债务承担连带责任（横向法人人格否认）。",
    ),
    (
        "67777777-7777-7777-7777-777777777716",
        STATUTE_COMPANY,
        "2023修订版",
        "第八十八条",
        "[2024-07-01, infinity)",
        False,
        "股东转让已认缴出资但未届出资期限的股权的，由受让人承担缴纳该出资的义务；受让人未按期足额缴纳出资的，转让人对受让人未按期缴纳的出资承担补充责任。未按期缴纳出资或抽逃出资转让股权的，转让人与受让人在出资不足范围内承担连带责任。",
    ),
    (
        "67777777-7777-7777-7777-777777777717",
        STATUTE_COMPANY,
        "2023修订版",
        "第一百八十条",
        "[2024-07-01, infinity)",
        False,
        "董事、监事、高级管理人员对公司负有忠实义务，应当采取措施避免自身利益与公司利益冲突，不得利用职权牟取不正当利益；对公司负有勤勉义务，执行职务应当为公司的最大利益尽到管理者通常应有的合理注意。",
    ),
    # --- 民法典（总则编 / 合同编 / 侵权责任编） ---
    (
        "67777777-7777-7777-7777-777777777703",
        STATUTE_CIVIL,
        "2020颁布版",
        "第五百八十四条",
        "[2021-01-01, infinity)",
        False,
        "当事人一方不履行合同义务或者履行合同义务不符合约定，造成对方损失的，损失赔偿额应当相当于因违约所造成的损失，包括合同履行后可以获得的利益（可得利益损失）；但是，不得超过违约一方订立合同时预见到或者应当预见到的因违约可能造成的损失。",
    ),
    (
        "67777777-7777-7777-7777-777777777704",
        STATUTE_CIVIL,
        "2020颁布版",
        "第五百八十五条",
        "[2021-01-01, infinity)",
        False,
        "约定的违约金低于造成的损失的，人民法院或者仲裁机构可以根据当事人的请求予以增加；约定的违约金过分高于造成的损失的，人民法院或者仲裁机构可以根据当事人的请求予以适当减少。",
    ),
    (
        "67777777-7777-7777-7777-777777777720",
        STATUTE_CIVIL,
        "2020颁布版",
        "第一百八十八条",
        "[2021-01-01, infinity)",
        False,
        "向人民法院请求保护民事权利的诉讼时效期间为三年。法律另有规定的，依照其规定。诉讼时效期间自权利人知道或者应当知道权利受到损害以及义务人之日起计算。",
    ),
    (
        "67777777-7777-7777-7777-777777777721",
        STATUTE_CIVIL,
        "2020颁布版",
        "第四百九十六条",
        "[2021-01-01, infinity)",
        False,
        "采用格式条款订立合同的，提供格式条款的一方应当遵循公平原则确定当事人之间的权利和义务，并采取合理的方式提示对方注意免除或者减轻其责任等与对方有重大利害关系的条款，按照对方的要求，对该条款予以说明。未履行提示或者说明义务致使对方没有注意或者理解的，对方可以主张该条款不成为合同的内容。",
    ),
    (
        "67777777-7777-7777-7777-777777777722",
        STATUTE_CIVIL,
        "2020颁布版",
        "第四百九十七条",
        "[2021-01-01, infinity)",
        False,
        "提供格式条款一方不合理地免除或者减轻其责任、加重对方责任、限制对方主要权利，或者排除对方主要权利的，该格式条款（霸王条款）无效。",
    ),
    (
        "67777777-7777-7777-7777-777777777723",
        STATUTE_CIVIL,
        "2020颁布版",
        "第五百二十七条",
        "[2021-01-01, infinity)",
        False,
        "应当先履行债务的当事人，有确切证据证明对方经营状况严重恶化、转移财产抽逃资金以逃避债务、丧失商业信誉或者有丧失或者可能丧失履行债务能力的其他情形的，可以行使不安抗辩权中止履行。",
    ),
    (
        "67777777-7777-7777-7777-777777777724",
        STATUTE_CIVIL,
        "2020颁布版",
        "第五百三十三条",
        "[2021-01-01, infinity)",
        False,
        "合同成立后，合同的基础条件发生了当事人在订立合同时无法预见的、不属于商业风险的重大变化，继续履行合同对于当事人一方明显不公平的，受不利影响的当事人可以与对方重新协商（情势变更）；在合理期限内协商不成的，当事人可以请求人民法院或者仲裁机构变更或者解除合同。",
    ),
    (
        "67777777-7777-7777-7777-777777777725",
        STATUTE_CIVIL,
        "2020颁布版",
        "第五百六十三条",
        "[2021-01-01, infinity)",
        False,
        "有下列情形之一的，当事人可以法定解除合同：因不可抗力致使不能实现合同目的；当事人一方迟延履行主要债务，经催告后在合理期限内仍未履行；当事人一方迟延履行债务或者有其他违约行为致使不能实现合同目的（根本违约）。",
    ),
    (
        "67777777-7777-7777-7777-777777777726",
        STATUTE_CIVIL,
        "2020颁布版",
        "第五百八十六条",
        "[2021-01-01, infinity)",
        False,
        "当事人可以约定一方向对方给付定金作为债权的担保。定金的数额由当事人约定；但是，不得超过主合同标的额的百分之二十（20%），超过部分不产生定金的效力。",
    ),
    (
        "67777777-7777-7777-7777-777777777727",
        STATUTE_CIVIL,
        "2020颁布版",
        "第五百八十七条",
        "[2021-01-01, infinity)",
        False,
        "给付定金的一方不履行债务或者履行债务不符合约定，致使不能实现合同目的的，无权请求返还定金；收受定金的一方不履行债务或者履行债务不符合约定，致使不能实现合同目的的，应当双倍返还定金（定金罚则）。",
    ),
    (
        "67777777-7777-7777-7777-777777777728",
        STATUTE_CIVIL,
        "2020颁布版",
        "第五百八十八条",
        "[2021-01-01, infinity)",
        False,
        "当事人既约定违约金，又约定定金的，一方违约时，对方可以选择适用违约金或者定金条款（不可同时并用违约金与定金罚则）。",
    ),
    (
        "67777777-7777-7777-7777-777777777729",
        STATUTE_CIVIL,
        "2020颁布版",
        "第五百九十条",
        "[2021-01-01, infinity)",
        False,
        "当事人一方因不可抗力不能履行合同的，根据不可抗力的影响，部分或者全部免除责任，但是法律另有规定的除外。因不可抗力不能履行合同的，应当及时通知对方，以减轻可能给对方造成的损失，并应当在合理期限内提供证明。",
    ),
    (
        "67777777-7777-7777-7777-77777777772a",
        STATUTE_CIVIL,
        "2020颁布版",
        "第一千二百零二条",
        "[2021-01-01, infinity)",
        False,
        "因产品存在缺陷造成他人损害的，生产者应当承担侵权责任（产品责任无过错归责原则）。",
    ),
    (
        "67777777-7777-7777-7777-77777777772b",
        STATUTE_CIVIL,
        "2020颁布版",
        "第一千二百零七条",
        "[2021-01-01, infinity)",
        False,
        "明知产品存在缺陷仍然生产、销售，或者没有依据前条规定采取有效补救措施，造成他人死亡或者健康严重损害的，被侵权人有权请求相应的惩罚性赔偿。",
    ),
    # --- 劳动合同法 ---
    (
        "67777777-7777-7777-7777-777777777730",
        STATUTE_LABOR,
        "2012修正版",
        "第十四条",
        "[2013-07-01, infinity)",
        False,
        "劳动者在该用人单位连续工作满十年的，或者连续订立二次固定期限劳动合同且无过错情形续订劳动合同的，除劳动者提出订立固定期限劳动合同外，应当订立无固定期限劳动合同。",
    ),
    (
        "67777777-7777-7777-7777-777777777731",
        STATUTE_LABOR,
        "2012修正版",
        "第十九条",
        "[2013-07-01, infinity)",
        False,
        "劳动合同期限三个月以上不满一年的，试用期不得超过一个月；一年以上不满三年的，试用期不得超过二个月；三年以上固定期限和无固定期限的劳动合同，试用期不得超过六个月。同一用人单位与同一劳动者只能约定一次试用期。",
    ),
    (
        "67777777-7777-7777-7777-777777777732",
        STATUTE_LABOR,
        "2012修正版",
        "第二十条",
        "[2013-07-01, infinity)",
        False,
        "劳动者在试用期的工资不得低于本单位相同岗位最低档工资或者劳动合同约定工资的百分之八十（80%），并不得低于用人单位所在地的最低工资标准。",
    ),
    (
        "67777777-7777-7777-7777-777777777733",
        STATUTE_LABOR,
        "2012修正版",
        "第二十四条",
        "[2013-07-01, infinity)",
        False,
        "竞业限制的人员限于用人单位的高级管理人员、高级技术人员和其他负有保密义务的人员。在解除或者终止劳动合同后，竞业限制期限不得超过二年（2年），用人单位须按月给予经济补偿。",
    ),
    (
        "67777777-7777-7777-7777-777777777734",
        STATUTE_LABOR,
        "2012修正版",
        "第四十七条",
        "[2013-07-01, infinity)",
        False,
        "经济补偿按劳动者在本单位工作的年限，每满一年支付一个月工资的标准向劳动者支付。六个月以上不满一年的，按一年计算；不满六个月的，向劳动者支付半个月工资的经济补偿。",
    ),
    (
        "67777777-7777-7777-7777-777777777735",
        STATUTE_LABOR,
        "2012修正版",
        "第八十二条",
        "[2013-07-01, infinity)",
        False,
        "用人单位自用工之日起超过一个月不满一年未与劳动者订立书面劳动合同的，应当向劳动者每月支付二倍的工资（未签书面合同双倍工资差额）。",
    ),
    (
        "67777777-7777-7777-7777-777777777736",
        STATUTE_LABOR,
        "2012修正版",
        "第八十七条",
        "[2013-07-01, infinity)",
        False,
        "用人单位违反本法规定解除或者终止劳动合同的，应当依照本法第四十七条规定的经济补偿标准的二倍向劳动者支付赔偿金（违法辞退2N赔偿金）。",
    ),
    # --- 民事诉讼法 ---
    (
        "67777777-7777-7777-7777-777777777705",
        STATUTE_PROC,
        "2023修正版",
        "第一百七十一条",
        "[2024-01-01, infinity)",
        False,
        "当事人不服地方人民法院第一审判决的，有权在判决书送达之日起十五日内向上一级人民法院提起上诉；不服裁定的，有权在裁定书送达之日起十日内提起上诉。",
    ),
    (
        "67777777-7777-7777-7777-777777777740",
        STATUTE_PROC,
        "2023修正版",
        "第六十七条",
        "[2024-01-01, infinity)",
        False,
        "当事人对自己提出的主张，有责任提供证据（谁主张谁举证原则）。当事人及其诉讼代理人因客观原因不能自行收集的证据，或者人民法院认为审理案件需要的证据，人民法院应当调查收集。",
    ),
    (
        "67777777-7777-7777-7777-777777777741",
        STATUTE_PROC,
        "2023修正版",
        "第一百零四条",
        "[2024-01-01, infinity)",
        False,
        "利害关系人因情况紧急，不立即申请保全将会使其合法权益受到难以弥补的损害的，可以在提起诉讼或者申请仲裁前向被保全财产所在地、被申请人住所地或者对案件有管辖权的人民法院申请采取诉前财产保全措施。人民法院接受申请后，必须在四十八小时（48小时）内作出裁定。",
    ),
    (
        "67777777-7777-7777-7777-777777777742",
        STATUTE_PROC,
        "2023修正版",
        "第一百三十条",
        "[2024-01-01, infinity)",
        False,
        "人民法院受理案件后，当事人对管辖权有异议的，应当在提交答辩状期间提出（管辖权异议）。人民法院对当事人提出的异议，应当审查。异议成立的，裁定将案件移送有管辖权的人民法院。",
    ),
]


def seed_l1_statutes(*, reembed_demo_chunks: bool = True) -> dict[str, int | str]:
    settings = get_settings()
    embedder = get_embedding_provider(settings)

    pg_host = os.getenv("POSTGRES_HOST", settings.postgres_host)
    pg_port = int(os.getenv("POSTGRES_PORT", str(settings.postgres_port)))
    pg_db = os.getenv("POSTGRES_DB", settings.postgres_db)
    migrator_user = os.getenv("POSTGRES_MIGRATOR_USER", "lexvault_migrator")
    migrator_pwd = os.getenv("POSTGRES_MIGRATOR_PASSWORD", "lexvault_migrator_dev_pwd")

    # Precompute segmented texts & embeddings in batch
    law_name_by_id = {sid: name for sid, name, *_ in STATUTES_MASTER}
    embed_inputs = [
        f"{law_name_by_id[s_id]} {vtag} {art} {content}"
        for _, s_id, vtag, art, _, _, content in STATUTE_VERSIONS
    ]
    vectors = embedder.embed_texts(embed_inputs)

    with psycopg.connect(
        host=pg_host, port=pg_port, dbname=pg_db, user=migrator_user, password=migrator_pwd
    ) as conn:
        with conn.transaction(), conn.cursor() as cur:
            for s_id, law_name, law_code, category, authority in STATUTES_MASTER:
                cur.execute(
                    """
                    INSERT INTO statutes (statute_id, law_name, law_code, category, issuing_authority)
                    VALUES (%s, %s, %s, %s, %s)
                    ON CONFLICT (statute_id) DO UPDATE
                        SET law_name = EXCLUDED.law_name,
                            issuing_authority = EXCLUDED.issuing_authority
                    """,
                    (s_id, law_name, law_code, category, authority),
                )

            upserted = 0
            for (sv_id, s_id, vtag, art, period, is_rep, content), vec in zip(STATUTE_VERSIONS, vectors):
                seg = segment_for_index(f"{law_name_by_id[s_id]} {vtag} {art} {content}")
                cur.execute(
                    """
                    INSERT INTO statute_versions (
                        statute_ver_id, statute_id, version_tag, article_no,
                        effective_period, is_repealed, content, segmented_text, embedding
                    ) VALUES (
                        %s, %s, %s, %s,
                        %s::daterange, %s, %s, %s, %s::vector
                    )
                    ON CONFLICT (statute_ver_id) DO UPDATE
                        SET version_tag = EXCLUDED.version_tag,
                            article_no = EXCLUDED.article_no,
                            effective_period = EXCLUDED.effective_period,
                            is_repealed = EXCLUDED.is_repealed,
                            content = EXCLUDED.content,
                            segmented_text = EXCLUDED.segmented_text,
                            embedding = EXCLUDED.embedding
                    """,
                    (sv_id, s_id, vtag, art, period, is_rep, content, seg, format_pgvector(vec)),
                )
                upserted += 1

            reembedded_chunks = 0
            if reembed_demo_chunks:
                cur.execute(
                    """
                    SELECT chunk_id, raw_content
                    FROM document_chunks
                    WHERE NOT (metadata ? 'synthetic_scale')
                    """
                )
                rows = cur.fetchall()
                if rows:
                    c_vecs = embedder.embed_texts([r[1] for r in rows])
                    for (cid, raw_c), cvec in zip(rows, c_vecs):
                        seg_c = segment_for_index(raw_c)
                        cur.execute(
                            """
                            UPDATE document_chunks
                            SET segmented_text = %s,
                                embedding = %s::vector
                            WHERE chunk_id = %s
                            """,
                            (seg_c, format_pgvector(cvec), cid),
                        )
                        reembedded_chunks += 1

    return {
        "statutes_master": len(STATUTES_MASTER),
        "statute_versions_upserted": upserted,
        "demo_chunks_reembedded": reembedded_chunks,
        "embedding_provider": embedder.provider_name,
    }


if __name__ == "__main__":
    summary = seed_l1_statutes(reembed_demo_chunks=True)
    print(f"[seed_statutes_l1] Done: {summary}")
