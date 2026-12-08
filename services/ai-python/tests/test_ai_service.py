"""
LexVault Sprint 3 — L2 Async Integration Test Suite (`services/ai-python`)

Verifies:
  P01. Health check (`lexvault_app`), shared HS256 JWT auth, and Base64 `X-Engine-Trace` header
  P02. Concurrent async connection-pool (`max_size=3`) `SET LOCAL` RLS zero cross-leakage
  P03. Redis Stream Outbox Worker (.pdf & .docx parsing, jieba + 1024-dim vectors, idempotent replay)
  P04. Temporal Legal RAG (2018 vs 2023 Company Law), Citation Guardrail, and SSE event stream
  P05. Redis Semantic Cache (exact + semantic neighbor <30ms, zero tokens) & RLS cache isolation
  P06. Case Review Agent 4-step PG Checkpoint persistence, reload recovery, HITL frozen schemas & RLS block
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import json
import sys
import uuid
from decimal import Decimal
from pathlib import Path
from uuid import UUID

import docx
import httpx
import pymupdf
import pytest

REPO_ROOT = Path(__file__).resolve().parents[3]
if str(REPO_ROOT / "benchmarks") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "benchmarks"))

from app.config import Settings
from app.main import create_app
from app.schemas import (
    AddMilestonePayload,
    CitationItem,
    ContractRiskFlagPayload,
    DraftTimeEntryPayload,
)
from app.security import AuthenticatedLawyer, issue_jwt_token
from app.services.rag_service import verify_and_guard_citations
from app.xray import HEADER_NAME
from seed_statutes_l1 import seed_l1_statutes

FIRM_ID = UUID("11111111-1111-1111-1111-111111111111")
CASE_A = UUID("44444444-4444-4444-4444-444444444401")
CASE_B_SECRET = UUID("44444444-4444-4444-4444-444444444402")

ZHANG = AuthenticatedLawyer(
    lawyer_id=UUID("22222222-2222-2222-2222-222222222201"),
    firm_id=FIRM_ID,
    bar_no="13101201610880001",
    full_name="张伟",
    email="zhangwei@starlaw.cn",
    role="PARTNER",
    department="商事争议与并购部",
    hourly_rate=Decimal("2800.00"),
)
LI = AuthenticatedLawyer(
    lawyer_id=UUID("22222222-2222-2222-2222-222222222202"),
    firm_id=FIRM_ID,
    bar_no="13101202011880002",
    full_name="李敏",
    email="limin@starlaw.cn",
    role="ASSOCIATE",
    department="公司业务部",
    hourly_rate=Decimal("1500.00"),
)
WANG = AuthenticatedLawyer(
    lawyer_id=UUID("22222222-2222-2222-2222-222222222203"),
    firm_id=FIRM_ID,
    bar_no="13101201810880003",
    full_name="王合规",
    email="wangcompliance@starlaw.cn",
    role="RISK_OFFICER",
    department="风控合规部",
    hourly_rate=Decimal("2000.00"),
)


def _decode_xray(resp: httpx.Response) -> dict:
    raw = resp.headers.get(HEADER_NAME)
    assert raw, f"Missing {HEADER_NAME} header"
    return json.loads(base64.b64decode(raw).decode("utf-8"))


@pytest.fixture(scope="module", autouse=True)
def _ensure_l1_corpus():
    seed_l1_statutes(reembed_demo_chunks=True)


@pytest.fixture
async def ai_client():
    # Intentionally constrain pool to max=3 to stress-test SET LOCAL RLS reuse!
    settings = Settings(
        PG_POOL_MIN_SIZE=1,
        PG_POOL_MAX_SIZE=3,
        AI_WORKER_AUTOSTART=False,
        LLM_PROVIDER="mock",
    )
    app = create_app(settings_override=settings)
    async with app.router.lifespan_context(app):
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://testserver") as client:
            yield client, app, settings


def _auth_headers(lawyer: AuthenticatedLawyer, settings: Settings) -> dict[str, str]:
    token = issue_jwt_token(lawyer, settings.jwt_secret)
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------------
# P01: Health, non-privileged lexvault_app, JWT auth, and X-Engine-Trace
# ---------------------------------------------------------------------------
async def test_p01_health_jwt_and_xray(ai_client):
    client, _, settings = ai_client

    r_health = await client.get("/api/v1/ai/health")
    assert r_health.status_code == 200
    body = r_health.json()
    assert body["success"] is True
    assert body["data"]["postgres_user"] == "lexvault_app"
    assert body["data"]["redis_connected"] is True
    assert body["data"]["embedding_dim"] == 1024

    xray = _decode_xray(r_health)
    assert xray["service"] == "ai-python"
    assert "latency_ms" in xray

    # Missing JWT -> 401
    r_unauth = await client.post("/api/v1/ai/rag/search", json={"query": "违约金"})
    assert r_unauth.status_code == 401

    # Invalid JWT -> 401
    r_bad = await client.post(
        "/api/v1/ai/rag/search",
        headers={"Authorization": "Bearer invalid.jwt.token"},
        json={"query": "违约金"},
    )
    assert r_bad.status_code == 401

    # Valid JWT -> 200 + RLS trace
    r_ok = await client.post(
        "/api/v1/ai/rag/search",
        headers=_auth_headers(ZHANG, settings),
        json={"query": "违约金过高调减", "as_of_date": "2026-12-08"},
    )
    assert r_ok.status_code == 200
    xray_ok = _decode_xray(r_ok)
    assert xray_ok["rls_context"]["lawyer_id"] == str(ZHANG.lawyer_id)
    assert xray_ok["rls_context"]["scope"] == "SET LOCAL (tx-bound)"


# ---------------------------------------------------------------------------
# P02: Concurrent connection pool (max=3) SET LOCAL RLS zero cross-leakage
# ---------------------------------------------------------------------------
async def test_p02_concurrent_pool_rls_zero_cross_leakage(ai_client):
    client, _, settings = ai_client
    h_zhang = _auth_headers(ZHANG, settings)
    h_li = _auth_headers(LI, settings)
    h_wang = _auth_headers(WANG, settings)

    async def probe(idx: int):
        if idx % 3 == 0:
            # Authorized 张伟 -> MUST see Project Falcon / 3.85亿元
            resp = await client.post(
                "/api/v1/ai/rag/search",
                headers=h_zhang,
                json={
                    "query": "Project Falcon 3.85亿元 收购报价",
                    "case_id": str(CASE_B_SECRET),
                    "include_statutes": False,
                },
            )
            assert resp.status_code == 200
            hits = resp.json()["data"]["hits"]
            assert any("3.85亿元" in h["content"] for h in hits), f"Zhang missed secret in task {idx}"
        elif idx % 3 == 1:
            # Unauthorized 李敏 -> MUST receive 0 rows from Case B!
            resp = await client.post(
                "/api/v1/ai/rag/search",
                headers=h_li,
                json={
                    "query": "Project Falcon 3.85亿元 收购报价",
                    "case_id": str(CASE_B_SECRET),
                    "include_statutes": False,
                },
            )
            assert resp.status_code == 200
            hits = resp.json()["data"]["hits"]
            assert hits == [], f"RLS LEAK to Li Min in task {idx}: {hits}"
        else:
            # Unauthorized 风控官王合规 (global search case_id=None) -> MUST NEVER see Case B!
            resp = await client.post(
                "/api/v1/ai/rag/search",
                headers=h_wang,
                json={
                    "query": "蓝鲸资本 云巅半导体 3.85亿元 Project Falcon",
                    "case_id": None,
                    "include_statutes": False,
                },
            )
            assert resp.status_code == 200
            hits = resp.json()["data"]["hits"]
            assert all("3.85亿元" not in h["content"] and "Falcon" not in h["content"] for h in hits)

    await asyncio.gather(*(probe(i) for i in range(12)))


# ---------------------------------------------------------------------------
# P03: Redis Stream Worker (.pdf + .docx parsing, indexing, idempotent replay)
# ---------------------------------------------------------------------------
async def test_p03_redis_stream_ingest_pdf_docx_and_idempotency(ai_client):
    client, app, settings = ai_client
    db = app.state.db
    redis = app.state.redis
    h_zhang = _auth_headers(ZHANG, settings)

    # Create a real 2-page PDF and a real DOCX in shared storage/
    doc_pdf_id = uuid.uuid4()
    ver_pdf_id = uuid.uuid4()
    pdf_rel = f"cases/{CASE_A}/{ver_pdf_id}/test_ruling_v1.pdf"
    pdf_path = settings.resolved_storage_dir / pdf_rel
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    pdf_doc = pymupdf.open()
    p1 = pdf_doc.new_page()
    p1.insert_text((72, 72), "Article 1: Supply Contract Penalty Review 45% clause test.")
    p2 = pdf_doc.new_page()
    p2.insert_text((72, 72), "Page 2 Notice: Ruling received on 2026-05-01, 15 days appeal redline.")
    pdf_bytes = pdf_doc.tobytes()
    pdf_doc.close()
    pdf_path.write_bytes(pdf_bytes)
    pdf_sha = hashlib.sha256(pdf_bytes).hexdigest()

    doc_docx_id = uuid.uuid4()
    ver_docx_id = uuid.uuid4()
    docx_rel = f"cases/{CASE_A}/{ver_docx_id}/test_memo_v1.docx"
    docx_path = settings.resolved_storage_dir / docx_rel
    docx_path.parent.mkdir(parents=True, exist_ok=True)
    d = docx.Document()
    d.add_paragraph("第一条：卖方星河供应商应于2026-06-15前完成设备交付验收。")
    d.add_paragraph("第二条：逾期超过30日未交货的，买方有权依法主张法定解除合同及可得利益赔偿。")
    d.save(str(docx_path))
    docx_sha = hashlib.sha256(docx_path.read_bytes()).hexdigest()

    ev_pdf_id = uuid.uuid4()
    ev_docx_id = uuid.uuid4()

    # Insert documents, document_versions, outbox_events (simulating Java DocumentService TX)
    async with db.lawyer_transaction(ZHANG) as conn:
        for did, vid, title, fname, rel, sha, eid in (
            (doc_pdf_id, ver_pdf_id, "测试PDF裁定书", "test_ruling_v1.pdf", pdf_rel, pdf_sha, ev_pdf_id),
            (doc_docx_id, ver_docx_id, "测试DOCX备忘录", "test_memo_v1.docx", docx_rel, docx_sha, ev_docx_id),
        ):
            await conn.execute(
                """
                INSERT INTO documents (doc_id, firm_id, case_id, doc_category, title, current_version_no, created_by)
                VALUES (%s, %s, %s, 'EVIDENCE', %s, 1, %s)
                """,
                (str(did), str(FIRM_ID), str(CASE_A), title, str(ZHANG.lawyer_id)),
            )
            await conn.execute(
                """
                INSERT INTO document_versions (
                    version_id, firm_id, case_id, doc_id, version_no,
                    file_name, storage_uri, sha256_hash, index_status, uploaded_by
                ) VALUES (%s, %s, %s, %s, 1, %s, %s, %s, 'PENDING', %s)
                """,
                (str(vid), str(FIRM_ID), str(CASE_A), str(did), fname, f"local://{rel}", sha, str(ZHANG.lawyer_id)),
            )
            payload_obj = {
                "firm_id": str(FIRM_ID),
                "case_id": str(CASE_A),
                "doc_id": str(did),
                "version_id": str(vid),
                "version_no": 1,
                "file_name": fname,
                "doc_category": "EVIDENCE",
                "sha256_hash": sha,
                "uploaded_by": str(ZHANG.lawyer_id),
                "storage_uri": f"local://{rel}",
                "is_version_upgrade": False,
            }
            await conn.execute(
                """
                INSERT INTO outbox_events (event_id, firm_id, aggregate_type, aggregate_id, event_type, payload, status)
                VALUES (%s, %s, 'DOCUMENT_VERSION', %s, 'DOC_VERSION_UPLOADED', %s::jsonb, 'SENT')
                """,
                (str(eid), str(FIRM_ID), str(vid), json.dumps(payload_obj, ensure_ascii=False)),
            )
            await redis.xadd(
                settings.outbox_stream_key,
                {
                    "event_id": str(eid),
                    "firm_id": str(FIRM_ID),
                    "aggregate_type": "DOCUMENT_VERSION",
                    "aggregate_id": str(vid),
                    "event_type": "DOC_VERSION_UPLOADED",
                    "payload": json.dumps(payload_obj, ensure_ascii=False),
                },
            )

    try:
        # Trigger ingestion via API
        r_poll = await client.post("/api/v1/ai/ingest/poll-once", headers=h_zhang)
        assert r_poll.status_code == 200
        poll_data = r_poll.json()["data"]
        assert poll_data["succeeded"] >= 2

        async with db.lawyer_transaction(ZHANG) as conn:
            cur = await conn.execute(
                "SELECT version_id::text, index_status FROM document_versions WHERE version_id = ANY(%s::uuid[])",
                ([str(ver_pdf_id), str(ver_docx_id)],),
            )
            statuses = {r["version_id"]: r["index_status"] for r in await cur.fetchall()}
            assert statuses[str(ver_pdf_id)] == "INDEXED"
            assert statuses[str(ver_docx_id)] == "INDEXED"

            cur_cnt = await conn.execute(
                "SELECT count(*) AS cnt FROM document_chunks WHERE version_id = %s",
                (str(ver_pdf_id),),
            )
            pdf_chunks_first = (await cur_cnt.fetchone())["cnt"]
            assert pdf_chunks_first >= 2  # 2 pages parsed!

            cur_ob = await conn.execute(
                "SELECT status FROM outbox_events WHERE event_id = %s",
                (str(ev_pdf_id),),
            )
            assert (await cur_ob.fetchone())["status"] == "DONE"

        # Replay the exact same PDF Outbox event -> chunk count MUST NOT duplicate!
        replay_payload = {
            "firm_id": str(FIRM_ID),
            "case_id": str(CASE_A),
            "doc_id": str(doc_pdf_id),
            "version_id": str(ver_pdf_id),
            "version_no": 1,
            "file_name": "test_ruling_v1.pdf",
            "doc_category": "EVIDENCE",
            "sha256_hash": pdf_sha,
            "uploaded_by": str(ZHANG.lawyer_id),
            "storage_uri": f"local://{pdf_rel}",
        }
        await redis.xadd(
            settings.outbox_stream_key,
            {
                "event_id": str(ev_pdf_id),
                "firm_id": str(FIRM_ID),
                "aggregate_type": "DOCUMENT_VERSION",
                "aggregate_id": str(ver_pdf_id),
                "event_type": "DOC_VERSION_UPLOADED",
                "payload": json.dumps(replay_payload, ensure_ascii=False),
            },
        )
        r_replay = await client.post("/api/v1/ai/ingest/poll-once", headers=h_zhang)
        assert r_replay.status_code == 200

        async with db.lawyer_transaction(ZHANG) as conn:
            cur_cnt2 = await conn.execute(
                "SELECT count(*) AS cnt FROM document_chunks WHERE version_id = %s",
                (str(ver_pdf_id),),
            )
            assert (await cur_cnt2.fetchone())["cnt"] == pdf_chunks_first
    finally:
        # Clean up test documents & temp files
        async with db.lawyer_transaction(ZHANG) as conn:
            await conn.execute(
                "DELETE FROM documents WHERE doc_id = ANY(%s::uuid[])",
                ([str(doc_pdf_id), str(doc_docx_id)],),
            )
            await conn.execute(
                "DELETE FROM outbox_events WHERE event_id = ANY(%s::uuid[])",
                ([str(ev_pdf_id), str(ev_docx_id)],),
            )
        pdf_path.unlink(missing_ok=True)
        docx_path.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# P04: Temporal RAG switch (2018 vs 2023), Citation Guardrail, and SSE Stream
# ---------------------------------------------------------------------------
async def test_p04_temporal_rag_citation_guardrail_and_sse(ai_client):
    client, _, settings = ai_client
    h_zhang = _auth_headers(ZHANG, settings)

    # Clear cache first for clean temporal test
    await client.delete("/api/v1/ai/rag/cache", headers=h_zhang)

    # 1. Temporal switch: 2023-05-01 -> 2018 Company Law ONLY
    r_2023 = await client.post(
        "/api/v1/ai/rag/chat",
        headers=h_zhang,
        json={
            "query": "有限责任公司注册资本认缴出资期限有没有统一法定时限？",
            "as_of_date": "2023-05-01",
            "use_cache": False,
        },
    )
    assert r_2023.status_code == 200
    d2023 = r_2023.json()["data"]
    labels_2023 = [c["citation_label"] for c in d2023["citations"]]
    assert any("2018修正版" in lbl for lbl in labels_2023)
    assert not any("2023修订版" in lbl for lbl in labels_2023)
    assert len(d2023["verified_citation_labels"]) >= 1
    assert d2023["stripped_hallucinated_labels"] == []

    # 2. Temporal switch: 2025-05-01 -> 2023 Company Law (5年内缴足) ONLY
    r_2025 = await client.post(
        "/api/v1/ai/rag/chat",
        headers=h_zhang,
        json={
            "query": "有限责任公司注册资本认缴出资期限有没有统一法定时限？",
            "as_of_date": "2025-05-01",
            "use_cache": False,
        },
    )
    assert r_2025.status_code == 200
    d2025 = r_2025.json()["data"]
    labels_2025 = [c["citation_label"] for c in d2025["citations"]]
    assert any("2023修订版" in lbl for lbl in labels_2025)
    assert not any("2018修正版" in lbl for lbl in labels_2025)
    assert "五年内" in d2025["answer"]

    # 3. Backend Citation Guardrail unit verification against hallucinated citations
    fake_answer = (
        "依据 [卷宗 P.3 §2] 与 [卷宗 P.99 §5] 以及 [中华人民共和国公司法(2099幻想版) 第九百条]，建议调减。"
    )
    real_cand = CitationItem(
        source_type="CASE_DOC",
        source_id=uuid.uuid4(),
        citation_label="卷宗 P.3 §2",
        content="45%违约金条款",
        rrf_score=0.03,
        rerank_score=0.88,
        page_no=3,
        para_index=2,
    )
    guarded, verified, stripped = verify_and_guard_citations(fake_answer, [real_cand])
    assert "[卷宗 P.3 §2]" in guarded
    assert "[卷宗 P.99 §5]" not in guarded
    assert "2099幻想版" not in guarded
    assert verified == ["卷宗 P.3 §2"]
    assert len(stripped) == 2

    # 4. SSE Streaming Chat endpoint
    r_sse = await client.post(
        "/api/v1/ai/rag/chat/stream",
        headers=h_zhang,
        json={
            "query": "本案违约金45%是否过高？依据民法典哪一条？",
            "case_id": str(CASE_A),
            "as_of_date": "2026-12-08",
            "use_cache": False,
        },
    )
    assert r_sse.status_code == 200
    assert "text/event-stream" in r_sse.headers["content-type"]
    raw_sse = r_sse.text
    assert "event: citations" in raw_sse
    assert "event: delta" in raw_sse
    assert "event: done" in raw_sse
    assert "event: trace" in raw_sse
    assert "卷宗 P.3 §2" in raw_sse


# ---------------------------------------------------------------------------
# P05: Redis Semantic Cache (<30ms exact + semantic hit) & RLS isolation
# ---------------------------------------------------------------------------
async def test_p05_redis_semantic_cache_and_rls_isolation(ai_client):
    client, _, settings = ai_client
    h_zhang = _auth_headers(ZHANG, settings)
    h_li = _auth_headers(LI, settings)

    await client.delete("/api/v1/ai/rag/cache", headers=h_zhang)

    # 1. Cold query -> MISS
    r1 = await client.post(
        "/api/v1/ai/rag/chat",
        headers=h_zhang,
        json={
            "query": "民法典第585条违约金过分高于损失适当减少",
            "as_of_date": "2026-12-08",
            "use_cache": True,
        },
    )
    assert r1.status_code == 200
    d1 = r1.json()["data"]
    assert d1["cache_hit"] is False

    # 2. Exact repeat -> EXACT_HIT (<30ms, 0 tokens)
    r2 = await client.post(
        "/api/v1/ai/rag/chat",
        headers=h_zhang,
        json={
            "query": "民法典第585条违约金过分高于损失适当减少",
            "as_of_date": "2026-12-08",
            "use_cache": True,
        },
    )
    assert r2.status_code == 200
    d2 = r2.json()["data"]
    assert d2["cache_hit"] is True
    assert d2["cache_mode"] == "EXACT_HIT"
    assert d2["token_in"] == 0 and d2["token_out"] == 0
    assert d2["latency_ms"] < 30.0

    # 3. Paraphrased repeat -> SEMANTIC_HIT (<30ms)
    r3 = await client.post(
        "/api/v1/ai/rag/chat",
        headers=h_zhang,
        json={
            "query": "民法典第585条约定违约金过分高于损失可以适当减少吗",
            "as_of_date": "2026-12-08",
            "use_cache": True,
        },
    )
    assert r3.status_code == 200
    d3 = r3.json()["data"]
    assert d3["cache_hit"] is True
    assert d3["cache_mode"].startswith("SEMANTIC_HIT")
    assert d3["latency_ms"] < 30.0

    # 4. RLS isolation in cache: Zhang warms Case B secret -> Li Min MUST NOT hit Zhang's cache!
    r_z_secret = await client.post(
        "/api/v1/ai/rag/chat",
        headers=h_zhang,
        json={
            "query": "蓝鲸资本收购云巅半导体初步报价是多少",
            "case_id": str(CASE_B_SECRET),
            "as_of_date": "2026-12-08",
            "include_statutes": False,
            "use_cache": True,
        },
    )
    assert r_z_secret.status_code == 200
    assert "3.85亿元" in r_z_secret.json()["data"]["answer"]

    r_l_secret = await client.post(
        "/api/v1/ai/rag/chat",
        headers=h_li,
        json={
            "query": "蓝鲸资本收购云巅半导体初步报价是多少",
            "case_id": str(CASE_B_SECRET),
            "as_of_date": "2026-12-08",
            "include_statutes": False,
            "use_cache": True,
        },
    )
    assert r_l_secret.status_code == 200
    dl = r_l_secret.json()["data"]
    assert dl["cache_hit"] is False
    assert "3.85亿元" not in dl["answer"]
    assert "Falcon" not in dl["answer"]
    assert dl["rls_blocked_notice"] is not None


# ---------------------------------------------------------------------------
# P06: Case Review Agent (PG Checkpoints + Frozen HITL Schemas + RLS Block)
# ---------------------------------------------------------------------------
async def test_p06_case_review_agent_checkpoints_hitl_and_rls(ai_client):
    client, app, settings = ai_client
    db = app.state.db
    h_zhang = _auth_headers(ZHANG, settings)
    h_li = _auth_headers(LI, settings)

    # Record core table counts before Agent runs (verify dual-service write boundary!)
    async with db.lawyer_transaction(ZHANG) as conn:
        ms_before = (await (await conn.execute("SELECT count(*) AS c FROM case_milestones WHERE case_id = %s", (str(CASE_A),))).fetchone())["c"]
        te_before = (await (await conn.execute("SELECT count(*) AS c FROM time_entries WHERE case_id = %s", (str(CASE_A),))).fetchone())["c"]

    # 1. Run FULL_REVIEW on Case A as Zhang Wei
    r_rev = await client.post(
        "/api/v1/ai/agents/review",
        headers=h_zhang,
        json={
            "case_id": str(CASE_A),
            "task_type": "FULL_REVIEW",
            "as_of_date": "2026-12-08",
        },
    )
    assert r_rev.status_code == 200
    data = r_rev.json()["data"]
    session_id = data["session_id"]

    # Verify 4 persisted PG checkpoints
    assert len(data["checkpoints"]) == 4
    assert [c["step_no"] for c in data["checkpoints"]] == [1, 2, 3, 4]

    # Verify all 3 HITL proposal types generated with frozen Sprint 2 Pydantic schemas!
    proposals = data["proposals"]
    types_created = {p["proposal_type"] for p in proposals}
    assert types_created == {"CONTRACT_RISK_FLAG", "ADD_MILESTONE", "DRAFT_TIME_ENTRY"}

    for p in proposals:
        assert p["status"] == "PENDING"
        if p["proposal_type"] == "ADD_MILESTONE":
            AddMilestonePayload.model_validate(p["structured_payload"])
        elif p["proposal_type"] == "DRAFT_TIME_ENTRY":
            DraftTimeEntryPayload.model_validate(p["structured_payload"])
        elif p["proposal_type"] == "CONTRACT_RISK_FLAG":
            ContractRiskFlagPayload.model_validate(p["structured_payload"])

    # Verify dual-service write boundary: Python Agent MUST NOT touch core business tables!
    async with db.lawyer_transaction(ZHANG) as conn:
        ms_after = (await (await conn.execute("SELECT count(*) AS c FROM case_milestones WHERE case_id = %s", (str(CASE_A),))).fetchone())["c"]
        te_after = (await (await conn.execute("SELECT count(*) AS c FROM time_entries WHERE case_id = %s", (str(CASE_A),))).fetchone())["c"]
        assert ms_after == ms_before
        assert te_after == te_before

    # 2. Simulate page reload -> restore checkpoints & proposals from PostgreSQL
    r_restore = await client.get(f"/api/v1/ai/agents/sessions/{session_id}", headers=h_zhang)
    assert r_restore.status_code == 200
    restored = r_restore.json()["data"]
    assert len(restored["checkpoints"]) == 4
    assert len(restored["proposals"]) == len(proposals)

    # 3. Unauthorized Li Min trying to run Agent on secret Case B -> 404 RLS blocked!
    r_attack = await client.post(
        "/api/v1/ai/agents/review",
        headers=h_li,
        json={
            "case_id": str(CASE_B_SECRET),
            "task_type": "FULL_REVIEW",
            "as_of_date": "2026-12-08",
        },
    )
    assert r_attack.status_code == 404
    assert r_attack.json()["code"] == "CASE_NOT_FOUND_OR_RLS_HIDDEN"

    # Cleanup test session checkpoints & proposals so DB stays tidy
    async with db.lawyer_transaction(ZHANG) as conn:
        await conn.execute("DELETE FROM ai_action_proposals WHERE session_id = %s", (session_id,))
        await conn.execute("DELETE FROM ai_agent_checkpoints WHERE session_id = %s", (session_id,))
