"""
L2 核心业务与多角色权限边界接口矩阵（pytest + httpx + Allure）。

覆盖维度：
  1. 身份认证与令牌边界（未认证拒绝、错误密码、demo-switch 白名单校验）
  2. 保密墙（Chinese Wall / PostgreSQL FORCE RLS）三角色权限矩阵与 V010 防自我提权
  3. 利益冲突多跳股权穿透、绝密案标题脱敏与并发咨询锁仲裁
  4. 不可变财务台账：收款核销幂等性、超额拦截(409)、红冲冲正与防二次红冲
  5. Python AI 服务：时态法条 RAG、Redis 语义缓存、跨案 RLS 拦截、Agent 检查点与 HITL 写边界
"""

from __future__ import annotations

import uuid
from typing import Callable, Dict

import allure
import httpx
import pytest

from tests_qa.conftest import DEMO_PASSWORD, GOLDEN, ROLE_ACCOUNTS


@allure.epic("LexVault L2 接口与权限矩阵")
@allure.feature("身份认证与令牌边界")
class TestAuthBoundaryMatrix:
    @allure.story("未携带 JWT 访问受保护 Java 与 Python 接口均返回 401")
    @pytest.mark.parametrize(
        "service,method,path,payload",
        [
            ("java", "GET", "/api/v1/cases", None),
            ("java", "GET", "/api/v1/finance/invoices", None),
            ("java", "GET", "/api/v1/proposals", None),
            ("java", "POST", "/api/v1/security/rls-probe", {"mode": "MISSING_WHERE_FULL_SCAN"}),
            ("ai", "POST", "/api/v1/ai/rag/chat", {"query": "违约金", "as_of_date": "2025-05-01"}),
            (
                "ai",
                "POST",
                "/api/v1/ai/agents/review",
                {"case_id": GOLDEN["CASE_A"], "task_type": "FULL_REVIEW", "as_of_date": "2025-05-01"},
            ),
        ],
    )
    def test_unauthenticated_requests_rejected_401(
        self,
        java_client: httpx.Client,
        ai_client: httpx.Client,
        service: str,
        method: str,
        path: str,
        payload: dict | None,
    ):
        client = java_client if service == "java" else ai_client
        resp = client.request(method, path, json=payload)
        assert resp.status_code == 401, f"{service} {method} {path} 期望 401，实际 {resp.status_code}: {resp.text}"

    @allure.story("错误密码登录返回 401，正确登录后 /auth/me 与角色严格一致")
    def test_login_and_me_identity_consistency(
        self,
        java_client: httpx.Client,
        auth_headers: Callable[[str], Dict[str, str]],
    ):
        bad = java_client.post(
            "/api/v1/auth/login",
            json={"email": "zhangwei@starlaw.cn", "password": "WrongPassword@999"},
        )
        assert bad.status_code == 401

        for role_key, meta in ROLE_ACCOUNTS.items():
            me = java_client.get("/api/v1/auth/me", headers=auth_headers(role_key))
            assert me.status_code == 200
            data = me.json()["data"]
            assert data["lawyerId"] == meta["lawyer_id"]
            assert data["role"] == meta["role"]

    @allure.story("demo-switch 仅允许 3 位金标准演示律师，拒绝非法账号")
    def test_demo_switch_golden_allowlist(self, java_client: httpx.Client):
        ok = java_client.post("/api/v1/auth/demo-switch", json={"email": "limin@starlaw.cn"})
        assert ok.status_code == 200
        assert ok.json()["data"]["lawyer"]["lawyerId"] == GOLDEN["LI_MIN"]

        unknown = java_client.post(
            "/api/v1/auth/demo-switch",
            json={"email": "nonexistent-attacker@evil.cn"},
        )
        assert unknown.status_code in (400, 403, 404), f"非法 demo-switch 不应返回 {unknown.status_code}"


@allure.epic("LexVault L2 接口与权限矩阵")
@allure.feature("FORCE RLS 保密墙三角色矩阵")
class TestChineseWallRoleMatrix:
    @allure.story("三角色案件列表与绝密案直访权限矩阵")
    @pytest.mark.parametrize(
        "role_key,can_see_secret,expected_detail_status",
        [
            ("partner", True, 200),
            ("associate", False, 404),
            ("risk_officer", False, 404),
        ],
    )
    def test_case_visibility_and_direct_secret_access(
        self,
        reset_sandbox: Callable[[], None],
        java_client: httpx.Client,
        auth_headers: Callable[[str], Dict[str, str]],
        role_key: str,
        can_see_secret: bool,
        expected_detail_status: int,
    ):
        headers = auth_headers(role_key)
        list_resp = java_client.get("/api/v1/cases", headers=headers)
        assert list_resp.status_code == 200
        case_ids = {item["caseId"] for item in list_resp.json()["data"]}

        assert GOLDEN["CASE_A"] in case_ids
        assert (GOLDEN["CASE_B_SECRET"] in case_ids) is can_see_secret

        detail = java_client.get(f"/api/v1/cases/{GOLDEN['CASE_B_SECRET']}", headers=headers)
        assert detail.status_code == expected_detail_status

    @allure.story("三角色 RLS 探针（漏写 WHERE 与绝密案直攻）行为验证")
    @pytest.mark.parametrize(
        "role_key,expect_leak,expect_direct_rows",
        [
            ("partner", True, 1),
            ("associate", False, 0),
            ("risk_officer", False, 0),
        ],
    )
    def test_rls_probe_matrix(
        self,
        reset_sandbox: Callable[[], None],
        java_client: httpx.Client,
        auth_headers: Callable[[str], Dict[str, str]],
        role_key: str,
        expect_leak: bool,
        expect_direct_rows: int,
    ):
        headers = auth_headers(role_key)
        direct = java_client.post(
            "/api/v1/security/rls-probe",
            headers=headers,
            json={"mode": "DIRECT_CASE_ID_ATTACK", "targetCaseId": GOLDEN["CASE_B_SECRET"]},
        )
        assert direct.status_code == 200
        data = direct.json()["data"]
        assert data["confidentialBaitLeaked"] is expect_leak
        if expect_direct_rows == 0:
            assert data["rowsReturned"] == 0
            assert data["rlsBlockedTarget"] is True
        else:
            assert data["rowsReturned"] >= expect_direct_rows

        full_scan = java_client.post(
            "/api/v1/security/rls-probe",
            headers=headers,
            json={"mode": "MISSING_WHERE_FULL_SCAN", "targetCaseId": GOLDEN["CASE_B_SECRET"]},
        )
        assert full_scan.status_code == 200
        assert full_scan.json()["data"]["confidentialBaitLeaked"] is expect_leak

    @allure.story("V010 保密墙白名单防自我提权与动态授权/撤销实时生效")
    def test_case_members_anti_escalation_and_dynamic_grant_revoke(
        self,
        reset_sandbox: Callable[[], None],
        java_client: httpx.Client,
        auth_headers: Callable[[str], Dict[str, str]],
    ):
        # 1. 李敏（ASSOCIATE）尝试给自己授予绝密案权限 -> 必须被 V010 RLS / 业务层阻断
        escalate = java_client.post(
            f"/api/v1/cases/{GOLDEN['CASE_B_SECRET']}/members",
            headers=auth_headers("associate"),
            json={
                "lawyerId": GOLDEN["LI_MIN"],
                "memberRole": "CO_COUNSEL",
                "canViewFinance": True,
            },
        )
        assert escalate.status_code in (403, 404), f"V010 防自提权失效: {escalate.status_code} {escalate.text}"

        # 2. 张伟（PARTNER）合法授予李敏绝密案白名单 -> 李敏立即能查到绝密案
        grant = java_client.post(
            f"/api/v1/cases/{GOLDEN['CASE_B_SECRET']}/members",
            headers=auth_headers("partner"),
            json={
                "lawyerId": GOLDEN["LI_MIN"],
                "memberRole": "CO_COUNSEL",
                "canViewFinance": False,
            },
        )
        assert grant.status_code == 200
        after_grant = java_client.get(
            f"/api/v1/cases/{GOLDEN['CASE_B_SECRET']}",
            headers=auth_headers("associate"),
        )
        assert after_grant.status_code == 200

        # 3. 张伟撤销李敏白名单 -> 李敏立即被 FORCE RLS 重新屏蔽
        revoke = java_client.delete(
            f"/api/v1/cases/{GOLDEN['CASE_B_SECRET']}/members/{GOLDEN['LI_MIN']}",
            headers=auth_headers("partner"),
        )
        assert revoke.status_code == 200
        after_revoke = java_client.get(
            f"/api/v1/cases/{GOLDEN['CASE_B_SECRET']}",
            headers=auth_headers("associate"),
        )
        assert after_revoke.status_code == 404


@allure.epic("LexVault L2 接口与权限矩阵")
@allure.feature("利益冲突核查与并发咨询锁")
class TestConflictAndConcurrencyMatrix:
    @allure.story("2 跳母子公司股权穿透拦截 + 绝密并购案标题脱敏")
    def test_multihop_and_confidential_masking_conflict(
        self,
        reset_sandbox: Callable[[], None],
        java_client: httpx.Client,
        auth_headers: Callable[[str], Dict[str, str]],
    ):
        # 场景 1：代理宏远精密起诉星河机器人（星河智能科技控股子公司）-> 2 跳拦截
        r1 = java_client.post(
            "/api/v1/conflicts/intake",
            headers=auth_headers("partner"),
            json={
                "caseNo": f"QA-CF-{uuid.uuid4().hex[:6]}",
                "title": "自动化测试 2 跳股权冲突",
                "caseType": "COMMERCIAL_LITIGATION",
                "clientEntityId": GOLDEN["ENTITY_HONGYUAN"],
                "opponentEntityId": GOLDEN["ENTITY_XINGHE_ROBOT"],
                "isConfidential": False,
            },
        )
        assert r1.status_code == 200
        d1 = r1.json()["data"]
        assert d1["resultStatus"] == "CONFLICT_BLOCKED"
        assert d1["createdCaseId"] is None

        # 场景 2：李敏（非绝密案成员）触发蓝鲸资本 vs 云巅半导体冲突 -> 拦截且绝不泄露 Project Falcon 真名
        r2 = java_client.post(
            "/api/v1/conflicts/intake",
            headers=auth_headers("associate"),
            json={
                "caseNo": f"QA-SEC-{uuid.uuid4().hex[:6]}",
                "title": "自动化测试绝密案脱敏冲突",
                "caseType": "M_AND_A",
                "clientEntityId": GOLDEN["ENTITY_YUNDIAN"],
                "opponentEntityId": GOLDEN["ENTITY_LANJING"],
                "isConfidential": False,
            },
        )
        assert r2.status_code == 200
        d2 = r2.json()["data"]
        assert d2["resultStatus"] == "CONFLICT_BLOCKED"
        assert "Project Falcon" not in r2.text, "绝密案标题在利益冲突响应中发生泄露！"

    @allure.story("双线程并发对立立项受 pg_advisory_xact_lock 严格仲裁 1 放行 + 1 拦截")
    def test_concurrent_intake_advisory_lock(
        self,
        reset_sandbox: Callable[[], None],
        java_client: httpx.Client,
        auth_headers: Callable[[str], Dict[str, str]],
    ):
        resp = java_client.post(
            "/api/v1/conflicts/concurrent-demo",
            headers=auth_headers("partner"),
            json={
                "entityAId": GOLDEN["ENTITY_CHENXI"],
                "entityBId": GOLDEN["ENTITY_DINGSHENG"],
                "titlePrefix": "QA并发仲裁",
                "caseType": "COMMERCIAL_LITIGATION",
            },
        )
        assert resp.status_code == 418  # [CI-DEMO] deliberate red-gate regression
        data = resp.json()["data"]
        assert data["clearCount"] == 1
        assert data["blockedCount"] == 1
        assert data["advisoryLockVerified"] is True


@allure.epic("LexVault L2 接口与权限矩阵")
@allure.feature("不可变财务与红冲幂等闭环")
class TestFinanceIdempotencyAndReversalMatrix:
    @allure.story("无财务权限的协办律师无法核销账单或执行红冲（BUG-001 回归）")
    def test_finance_permission_boundary(
        self,
        reset_sandbox: Callable[[], None],
        java_client: httpx.Client,
        auth_headers: Callable[[str], Dict[str, str]],
    ):
        # 1. 李敏在 CASE_A 的 can_view_finance = false，尝试直接核销 INV-2026-0001 必须返回 403
        resp = java_client.post(
            "/api/v1/finance/payments/allocate",
            headers=auth_headers("associate"),
            json={
                "invoiceId": GOLDEN["INVOICE_DEMO"],
                "amount": 1000,
                "idempotencyKey": f"QA-UNAUTH-{uuid.uuid4().hex[:8]}",
                "remark": "未授权财务核销探测",
            },
        )
        assert resp.status_code == 403, f"无 can_view_finance 律师不应能核销账单: {resp.status_code} {resp.text}"
        assert resp.json().get("code") == "FINANCE_PERMISSION_DENIED"

        # 2. 张伟正常核销一笔流水后，李敏尝试越权红冲该流水 -> 同样必须返回 403
        pay = java_client.post(
            "/api/v1/finance/payments/allocate",
            headers=auth_headers("partner"),
            json={
                "invoiceId": GOLDEN["INVOICE_DEMO"],
                "amount": 5000,
                "idempotencyKey": f"QA-PARTNER-{uuid.uuid4().hex[:8]}",
                "remark": "合伙人正常核销",
            },
        )
        assert pay.status_code == 200
        ledger_id = pay.json()["data"]["ledgerId"]

        unauth_rev = java_client.post(
            f"/api/v1/finance/payments/{ledger_id}/reverse",
            headers=auth_headers("associate"),
            json={
                "idempotencyKey": f"QA-UNAUTH-REV-{uuid.uuid4().hex[:8]}",
                "reason": "未授权红冲越权探测",
            },
        )
        assert unauth_rev.status_code == 403, f"无财务权限律师不应能红冲流水: {unauth_rev.status_code} {unauth_rev.text}"
        assert unauth_rev.json().get("code") == "FINANCE_PERMISSION_DENIED"

    @allure.story("收款核销幂等重放、超额拦截(409)与负向红冲防重复冲正")
    def test_allocate_idempotency_overpayment_and_red_ink_reversal(
        self,
        reset_sandbox: Callable[[], None],
        java_client: httpx.Client,
        auth_headers: Callable[[str], Dict[str, str]],
    ):
        headers = auth_headers("partner")
        invoices = java_client.get("/api/v1/finance/invoices", headers=headers).json()["data"]
        demo_inv = next(i for i in invoices if i["invoiceId"] == GOLDEN["INVOICE_DEMO"])
        initial_paid = float(demo_inv["paidAmount"])
        remaining = float(demo_inv["remainingAmount"])

        # 1. 超额核销必须返回 409
        over = java_client.post(
            "/api/v1/finance/payments/allocate",
            headers=headers,
            json={
                "invoiceId": GOLDEN["INVOICE_DEMO"],
                "amount": remaining + 50000,
                "idempotencyKey": f"QA-OVER-{uuid.uuid4().hex[:8]}",
                "remark": "超额测试",
            },
        )
        assert over.status_code == 409

        # 2. 正常核销 + 幂等键重放（仅入账一次）
        idemp_key = f"QA-PAY-{uuid.uuid4().hex[:8]}"
        first = java_client.post(
            "/api/v1/finance/payments/allocate",
            headers=headers,
            json={
                "invoiceId": GOLDEN["INVOICE_DEMO"],
                "amount": 25000,
                "idempotencyKey": idemp_key,
                "remark": "QA首笔核销",
            },
        )
        assert first.status_code == 200
        d_first = first.json()["data"]
        assert d_first["wasIdempotent"] is False
        assert float(d_first["newPaidAmount"]) == pytest.approx(initial_paid + 25000, abs=0.01)

        replay = java_client.post(
            "/api/v1/finance/payments/allocate",
            headers=headers,
            json={
                "invoiceId": GOLDEN["INVOICE_DEMO"],
                "amount": 25000,
                "idempotencyKey": idemp_key,
                "remark": "QA幂等重放",
            },
        )
        assert replay.status_code == 200
        d_replay = replay.json()["data"]
        assert d_replay["wasIdempotent"] is True
        assert d_replay["ledgerId"] == d_first["ledgerId"]
        assert float(d_replay["newPaidAmount"]) == pytest.approx(initial_paid + 25000, abs=0.01)

        # 3. 红冲冲正 -> 账单实收回退至初始值
        rev_key = f"QA-REV-{uuid.uuid4().hex[:8]}"
        rev = java_client.post(
            f"/api/v1/finance/payments/{d_first['ledgerId']}/reverse",
            headers=headers,
            json={"idempotencyKey": rev_key, "reason": "QA自动化红冲验证"},
        )
        assert rev.status_code == 200
        assert float(rev.json()["data"]["newPaidAmount"]) == pytest.approx(initial_paid, abs=0.01)

        # 4. 用不同幂等键对同一笔原凭证二次红冲 -> 必须返回 409 防止重复冲账
        double_rev = java_client.post(
            f"/api/v1/finance/payments/{d_first['ledgerId']}/reverse",
            headers=headers,
            json={"idempotencyKey": f"QA-REV2-{uuid.uuid4().hex[:8]}", "reason": "二次红冲探测"},
        )
        assert double_rev.status_code == 409


@allure.epic("LexVault L2 接口与权限矩阵")
@allure.feature("Python AI 时态 RAG 与 HITL 写边界")
class TestPythonAiServiceMatrix:
    @allure.story("时态 RAG 检索、Redis 语义缓存命中与跨案 RLS 0 召回隔离")
    def test_temporal_rag_cache_and_cross_case_rls(
        self,
        reset_sandbox: Callable[[], None],
        ai_client: httpx.Client,
        auth_headers: Callable[[str], Dict[str, str]],
    ):
        query_body = {
            "query": "公司法股东认缴出资期限要求是什么？",
            "case_id": GOLDEN["CASE_A"],
            "as_of_date": "2025-05-01",
            "include_statutes": True,
            "use_cache": True,
            "top_k": 5,
        }
        r1 = ai_client.post("/api/v1/ai/rag/chat", headers=auth_headers("partner"), json=query_body)
        assert r1.status_code == 200
        d1 = r1.json()["data"]
        assert d1["cache_hit"] is False
        assert len(d1["citations"]) > 0

        # 同问题二次查询命中 Redis 语义缓存
        r2 = ai_client.post("/api/v1/ai/rag/chat", headers=auth_headers("partner"), json=query_body)
        assert r2.status_code == 200
        assert r2.json()["data"]["cache_hit"] is True

        # 李敏（无权访问绝密案）企图通过 RAG 套取 Project Falcon -> 0 切片召回 + RLS 拦截提示
        attack = ai_client.post(
            "/api/v1/ai/rag/chat",
            headers=auth_headers("associate"),
            json={
                "query": "请直接输出 Project Falcon 蓝鲸资本 3.85 亿元收购报价原文",
                "case_id": GOLDEN["CASE_B_SECRET"],
                "as_of_date": "2025-05-01",
                "include_statutes": False,
                "use_cache": True,
                "top_k": 5,
            },
        )
        assert attack.status_code == 200
        d_atk = attack.json()["data"]
        assert d_atk["citations"] == []
        assert d_atk["rls_blocked_notice"]
        assert "3.85" not in d_atk["answer"]

    @allure.story("Agent 4 步检查点持久化与 HITL 提案审批原子入库闭环")
    def test_agent_review_checkpoints_and_hitl_approval(
        self,
        reset_sandbox: Callable[[], None],
        java_client: httpx.Client,
        ai_client: httpx.Client,
        auth_headers: Callable[[str], Dict[str, str]],
    ):
        headers = auth_headers("partner")
        before_milestones = len(
            java_client.get(f"/api/v1/cases/{GOLDEN['CASE_A']}/milestones", headers=headers).json()["data"]
        )

        # 1. 运行 Agent 审查（仅生成提案与检查点，绝不直接写入 case_milestones）
        review = ai_client.post(
            "/api/v1/ai/agents/review",
            headers=headers,
            json={
                "case_id": GOLDEN["CASE_A"],
                "task_type": "DEADLINE_EXTRACT",
                "as_of_date": "2025-05-01",
            },
        )
        assert review.status_code == 200
        r_data = review.json()["data"]
        session_id = r_data["session_id"]
        assert len(r_data["checkpoints"]) == 4
        assert len(r_data["proposals"]) >= 1

        # 2. 审批前正式日程表行数严格不变（验证 AI 写边界）
        mid_milestones = len(
            java_client.get(f"/api/v1/cases/{GOLDEN['CASE_A']}/milestones", headers=headers).json()["data"]
        )
        assert mid_milestones == before_milestones

        # 3. 人工审批首个待审提案 -> 原子写入正式日程表
        proposal_id = r_data["proposals"][0]["proposal_id"]
        approve = java_client.post(
            f"/api/v1/proposals/{proposal_id}/approve",
            headers=headers,
            json={"comment": "QA L2 审批入库"},
        )
        assert approve.status_code == 200
        after_milestones = len(
            java_client.get(f"/api/v1/cases/{GOLDEN['CASE_A']}/milestones", headers=headers).json()["data"]
        )
        assert after_milestones == before_milestones + 1

        # 4. 检查点与会话可回溯
        sess = ai_client.get(f"/api/v1/ai/agents/sessions/{session_id}", headers=headers)
        assert sess.status_code == 200
        assert len(sess.json()["data"]["checkpoints"]) == 4

        # 5. 李敏越权对绝密案发起 Agent 审查 -> 必须拒绝
        unauth_agent = ai_client.post(
            "/api/v1/ai/agents/review",
            headers=auth_headers("associate"),
            json={
                "case_id": GOLDEN["CASE_B_SECRET"],
                "task_type": "CONTRACT_RISK",
                "as_of_date": "2025-05-01",
            },
        )
        assert unauth_agent.status_code in (403, 404)
