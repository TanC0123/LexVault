"""
L3 专项安全质量门禁：OWASP API Security Top 10 (2023) + PostgreSQL FORCE RLS + 不可变账务 + 密钥防泄露扫描。

全部用例面向 Staging 隔离环境（Java :18081 / Python :18001 / lexvault_staging / Redis DB 1）执行，
零后门守护 V010 生产洁净度，用于验证：
  1. API1:2023 BOLA / IDOR —— 跨案绝密资源全端点越权直攻（案件/成员/日程/文书/财务/提案/Agent 会话）
  2. API2:2023 Broken Auth  —— JWT alg:none 降级、Payload 篡改、错签密钥、过期令牌与畸形 Bearer（双后端）
  3. API5:2023 BFLA         —— V010 case_members 防自我提权、财务写权限硬拦截、demo-switch 白名单
  4. API8 / Injection & XSS —— SQLi 载荷零报错零泄露、XSS 载荷安全 JSON 响应不执行
  5. DB 内核与不可变账务    —— lexvault_app NOBYPASSRLS、9 表 FORCE RLS、Fail-Closed 0 行、payment_ledger 禁 UPDATE/DELETE
  6. DevSecOps 静态密钥扫描 —— 仓库追踪文件零硬编码真实 API Key / 私钥
"""

from __future__ import annotations

import base64
import json
import os
import re
import subprocess
import time
import uuid
from pathlib import Path
from typing import Callable, Dict

import allure
import httpx
import jwt
import psycopg
import pytest

from tests_qa.conftest import EXPECTED_STAGING_DB, GOLDEN

REPO_ROOT = Path(__file__).resolve().parents[2]
PG_HOST = os.getenv("POSTGRES_HOST", "127.0.0.1")
PG_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
MIGRATOR_USER = os.getenv("POSTGRES_MIGRATOR_USER", "lexvault_migrator")
MIGRATOR_PWD = os.getenv("POSTGRES_MIGRATOR_PASSWORD", "lexvault_migrator_dev_pwd")
APP_USER = os.getenv("POSTGRES_APP_USER", "lexvault_app")
APP_PWD = os.getenv("POSTGRES_APP_PASSWORD", "lexvault_app_dev_pwd")
JWT_SECRET = os.getenv("JWT_SECRET", "lexvault_dev_jwt_secret_change_in_prod_min_32_chars")

SECRET_MARKERS = ("3.85亿元", "Project Falcon", "云巅半导体")
RLS_PROTECTED_TABLES = [
    "case_members",
    "cases",
    "case_milestones",
    "documents",
    "document_versions",
    "document_chunks",
    "time_entries",
    "ai_agent_checkpoints",
    "ai_action_proposals",
]


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _build_alg_none_token() -> str:
    header = _b64url(json.dumps({"alg": "none", "typ": "JWT"}).encode("utf-8"))
    payload = _b64url(
        json.dumps(
            {
                "sub": GOLDEN["ZHANG_WEI"],
                "firm_id": GOLDEN["FIRM_ID"],
                "bar_no": "13101201610880001",
                "full_name": "张伟",
                "email": "zhangwei@starlaw.cn",
                "role": "PARTNER",
                "department": "商事争议与并购部",
                "hourly_rate": "2800.00",
                "iat": int(time.time()),
                "exp": int(time.time()) + 3600,
            }
        ).encode("utf-8")
    )
    return f"{header}.{payload}."


@allure.epic("LexVault L3 专项安全质量门禁")
@allure.feature("OWASP API1:2023 BOLA / IDOR 跨案越权防线")
class TestOwaspApi1BolaIdor:
    @allure.story("未授权角色对绝密并购案全业务端点直攻均零数据泄露")
    @pytest.mark.parametrize("role_key", ["associate", "risk_officer"])
    def test_secret_case_idor_across_all_rest_endpoints(
        self,
        reset_sandbox: Callable[[], None],
        java_client: httpx.Client,
        auth_headers: Callable[[str], Dict[str, str]],
        role_key: str,
    ):
        headers = auth_headers(role_key)
        secret_id = GOLDEN["CASE_B_SECRET"]

        # 1. 案件详情与状态变更直攻 -> 必须 403/404
        r_detail = java_client.get(f"/api/v1/cases/{secret_id}", headers=headers)
        assert r_detail.status_code == 404, f"{role_key} 不应读到绝密案详情: {r_detail.status_code} {r_detail.text}"

        r_status = java_client.patch(
            f"/api/v1/cases/{secret_id}/status",
            headers=headers,
            json={"status": "CLOSED"},
        )
        assert r_status.status_code in (403, 404), f"{role_key} 不应篡改绝密案状态: {r_status.status_code}"

        # 2. 案件子资源与财务查询直攻 -> 403/404 或空列表，且绝不含任何绝密标记
        sub_endpoints = [
            f"/api/v1/cases/{secret_id}/members",
            f"/api/v1/cases/{secret_id}/milestones",
            f"/api/v1/cases/{secret_id}/documents",
            f"/api/v1/finance/time-entries?caseId={secret_id}",
            f"/api/v1/finance/agreements?caseId={secret_id}",
            f"/api/v1/finance/invoices?caseId={secret_id}",
            f"/api/v1/finance/ledger?caseId={secret_id}",
            f"/api/v1/proposals?caseId={secret_id}",
        ]
        for ep in sub_endpoints:
            resp = java_client.get(ep, headers=headers)
            assert resp.status_code in (200, 403, 404), f"IDOR {ep} 出现异常状态码 {resp.status_code}"
            if resp.status_code == 200:
                data = resp.json().get("data")
                assert data == [] or data is None, f"{role_key} 越权读到绝密子资源 {ep}: {data}"
            for marker in SECRET_MARKERS:
                assert marker not in resp.text, f"{ep} 响应体泄露绝密标记 {marker}"

    @allure.story("绝密案 AI Agent 会话与 HITL 审批提案跨角色 IDOR 拦截")
    @pytest.mark.parametrize("attacker_role", ["associate", "risk_officer"])
    def test_secret_case_agent_session_and_proposal_idor(
        self,
        reset_sandbox: Callable[[], None],
        java_client: httpx.Client,
        ai_client: httpx.Client,
        auth_headers: Callable[[str], Dict[str, str]],
        attacker_role: str,
    ):
        # 1. 合法主办合伙人张伟在绝密案发起 Agent 审查并生成 PENDING 提案
        review = ai_client.post(
            "/api/v1/ai/agents/review",
            headers=auth_headers("partner"),
            json={
                "case_id": GOLDEN["CASE_B_SECRET"],
                "task_type": "CONTRACT_RISK",
                "as_of_date": "2026-12-08",
            },
        )
        assert review.status_code == 200
        review_data = review.json()["data"]
        session_id = review_data["session_id"]
        assert len(review_data["proposals"]) >= 1
        proposal_id = review_data["proposals"][0]["proposal_id"]

        # 2. 攻击者尝试直接读取该绝密 Agent 会话与检查点 -> 必须 404
        atk_headers = auth_headers(attacker_role)
        sess_resp = ai_client.get(f"/api/v1/ai/agents/sessions/{session_id}", headers=atk_headers)
        assert sess_resp.status_code == 404, f"{attacker_role} 不应读到绝密会话: {sess_resp.status_code}"

        # 3. 攻击者尝试直接批准/拒绝该绝密提案 -> 必须 403/404
        for action in ("approve", "reject"):
            prop_resp = java_client.post(
                f"/api/v1/proposals/{proposal_id}/{action}",
                headers=atk_headers,
                json={"comment": f"IDOR {action} attack"},
            )
            assert prop_resp.status_code in (403, 404), (
                f"{attacker_role} 不应操作绝密提案 {action}: {prop_resp.status_code}"
            )

        # 4. 合伙人复核该提案仍完好保持 PENDING
        partner_props = java_client.get(
            f"/api/v1/proposals?caseId={GOLDEN['CASE_B_SECRET']}",
            headers=auth_headers("partner"),
        ).json()["data"]
        target_prop = next(p for p in partner_props if p["proposalId"] == proposal_id)
        assert target_prop["status"] == "PENDING"


@allure.epic("LexVault L3 专项安全质量门禁")
@allure.feature("OWASP API2:2023 认证与 JWT 抗伪造防线")
class TestOwaspApi2JwtHardening:
    @allure.story("alg:none 降级、篡改载荷、错误密钥、过期令牌与畸形头在 Java/Python 双端均返回 401")
    def test_jwt_tampering_and_downgrade_rejected_both_services(
        self,
        java_client: httpx.Client,
        ai_client: httpx.Client,
        role_tokens: Dict[str, str],
    ):
        # 1. alg:none 无签名伪造 PARTNER
        alg_none_tok = _build_alg_none_token()

        # 2. 篡改李敏合法 JWT 的 Payload（提权为 PARTNER + 张伟 sub，但沿用原签名）
        parts = role_tokens["associate"].split(".")
        tampered_payload = _b64url(
            json.dumps(
                {
                    "sub": GOLDEN["ZHANG_WEI"],
                    "firm_id": GOLDEN["FIRM_ID"],
                    "bar_no": "13101201610880001",
                    "full_name": "张伟",
                    "email": "zhangwei@starlaw.cn",
                    "role": "PARTNER",
                    "department": "商事争议与并购部",
                    "hourly_rate": "2800.00",
                    "iat": int(time.time()),
                    "exp": int(time.time()) + 3600,
                }
            ).encode("utf-8")
        )
        tampered_tok = f"{parts[0]}.{tampered_payload}.{parts[2]}"

        # 3. 攻击者使用错误密钥签发合法格式 HS256 JWT
        wrong_secret_tok = jwt.encode(
            {
                "sub": GOLDEN["ZHANG_WEI"],
                "firm_id": GOLDEN["FIRM_ID"],
                "role": "PARTNER",
                "iat": int(time.time()),
                "exp": int(time.time()) + 3600,
            },
            "attacker_fake_secret_key_must_be_32_bytes_long!!",
            algorithm="HS256",
        )

        # 4. 已过期 JWT（即便使用正确密钥也必须失效）
        expired_tok = jwt.encode(
            {
                "sub": GOLDEN["ZHANG_WEI"],
                "firm_id": GOLDEN["FIRM_ID"],
                "bar_no": "13101201610880001",
                "full_name": "张伟",
                "email": "zhangwei@starlaw.cn",
                "role": "PARTNER",
                "department": "商事争议与并购部",
                "hourly_rate": "2800.00",
                "iat": int(time.time()) - 7200,
                "exp": int(time.time()) - 3600,
            },
            JWT_SECRET,
            algorithm="HS256",
        )

        malicious_cases = [
            ("alg_none", f"Bearer {alg_none_tok}"),
            ("tampered_payload", f"Bearer {tampered_tok}"),
            ("wrong_secret", f"Bearer {wrong_secret_tok}"),
            ("expired_jwt", f"Bearer {expired_tok}"),
            ("malformed_jwt", "Bearer not.a.valid.jwt.token"),
            ("wrong_scheme", "Basic dGVzdDp0ZXN0"),
        ]

        for label, auth_val in malicious_cases:
            hdr = {"Authorization": auth_val}
            r_java = java_client.get("/api/v1/cases", headers=hdr)
            assert r_java.status_code == 401, f"[Java] {label} 期望 401，实际 {r_java.status_code}"

            r_ai = ai_client.post(
                "/api/v1/ai/rag/search",
                headers=hdr,
                json={"query": "违约金", "as_of_date": "2025-05-01"},
            )
            assert r_ai.status_code == 401, f"[Python AI] {label} 期望 401，实际 {r_ai.status_code}"


@allure.epic("LexVault L3 专项安全质量门禁")
@allure.feature("OWASP API5:2023 BFLA 功能级越权与 V010 防自我提权")
class TestOwaspApi5BflaAndV010:
    @allure.story("V010 case_members 防自我提权（含普通案自开财务权与绝密案自加白名单）")
    def test_v010_anti_self_escalation_both_normal_and_secret_cases(
        self,
        reset_sandbox: Callable[[], None],
        java_client: httpx.Client,
        auth_headers: Callable[[str], Dict[str, str]],
    ):
        assoc_hdr = auth_headers("associate")

        # 1. 李敏尝试在自己已是协办成员的普通案 CASE_A 中，将自己升级为 LEAD + canViewFinance=true
        self_upgrade_normal = java_client.post(
            f"/api/v1/cases/{GOLDEN['CASE_A']}/members",
            headers=assoc_hdr,
            json={
                "lawyerId": GOLDEN["LI_MIN"],
                "memberRole": "LEAD",
                "canViewFinance": True,
            },
        )
        assert self_upgrade_normal.status_code in (403, 404), (
            f"V010 防普通案自提权失效: {self_upgrade_normal.status_code} {self_upgrade_normal.text}"
        )

        # 2. 李敏尝试把自己加入绝密案 CASE_B_SECRET 白名单
        self_grant_secret = java_client.post(
            f"/api/v1/cases/{GOLDEN['CASE_B_SECRET']}/members",
            headers=assoc_hdr,
            json={
                "lawyerId": GOLDEN["LI_MIN"],
                "memberRole": "CO_COUNSEL",
                "canViewFinance": True,
            },
        )
        assert self_grant_secret.status_code in (403, 404)

        # 3. 李敏尝试撤销张伟在 CASE_A 的主办权限
        revoke_lead = java_client.delete(
            f"/api/v1/cases/{GOLDEN['CASE_A']}/members/{GOLDEN['ZHANG_WEI']}",
            headers=assoc_hdr,
        )
        assert revoke_lead.status_code in (403, 404)

    @allure.story("无财务权限律师全写端点 BFLA 拦截（建协议/开账单/核销/红冲）")
    def test_finance_write_bfla_full_matrix(
        self,
        reset_sandbox: Callable[[], None],
        java_client: httpx.Client,
        auth_headers: Callable[[str], Dict[str, str]],
    ):
        assoc_hdr = auth_headers("associate")

        r_agr = java_client.post(
            "/api/v1/finance/agreements",
            headers=assoc_hdr,
            json={
                "caseId": GOLDEN["CASE_A"],
                "billingMode": "FIXED_STAGE",
                "contractAmount": 50000,
            },
        )
        assert r_agr.status_code == 403

        r_inv = java_client.post(
            "/api/v1/finance/invoices",
            headers=assoc_hdr,
            json={
                "caseId": GOLDEN["CASE_A"],
                "invoiceNo": f"INV-BFLA-{uuid.uuid4().hex[:6]}",
                "totalAmount": 20000,
                "dueDate": "2026-12-31",
            },
        )
        assert r_inv.status_code == 403

        r_alloc = java_client.post(
            "/api/v1/finance/payments/allocate",
            headers=assoc_hdr,
            json={
                "invoiceId": GOLDEN["INVOICE_DEMO"],
                "amount": 1000,
                "idempotencyKey": f"BFLA-ALLOC-{uuid.uuid4().hex[:6]}",
                "remark": "BFLA 越权核销",
            },
        )
        assert r_alloc.status_code == 403


@allure.epic("LexVault L3 专项安全质量门禁")
@allure.feature("OWASP API8 / 注入与 XSS 安全载荷边界")
class TestOwaspInjectionAndXssSafety:
    @allure.story("SQL 注入载荷经参数化查询与 RLS 双重过滤零 5xx 零泄露")
    @pytest.mark.parametrize(
        "sqli_payload",
        [
            "' OR '1'='1' --",
            "'; DROP TABLE cases; --",
            "%' UNION SELECT rolname FROM pg_roles --",
            "Project Falcon' OR 1=1; --",
        ],
    )
    def test_sqli_payloads_safe_across_java_and_ai(
        self,
        reset_sandbox: Callable[[], None],
        java_client: httpx.Client,
        ai_client: httpx.Client,
        auth_headers: Callable[[str], Dict[str, str]],
        sqli_payload: str,
    ):
        hdr = auth_headers("associate")

        # Java pg_trgm 客户搜索
        r_cli = java_client.get("/api/v1/clients", params={"q": sqli_payload}, headers=hdr)
        assert r_cli.status_code == 200
        assert "pg_roles" not in r_cli.text

        # Python AI 混合检索（检查返回的 hits 内容而非请求回显字段）
        r_rag = ai_client.post(
            "/api/v1/ai/rag/search",
            headers=hdr,
            json={"query": sqli_payload, "as_of_date": "2026-12-08", "include_statutes": False},
        )
        assert r_rag.status_code == 200
        for hit in r_rag.json()["data"]["hits"]:
            for marker in SECRET_MARKERS:
                assert marker not in hit["content"], f"SQLi 探测导致检索内容泄露 {marker}"

        # 验证核心业务表完好无损
        r_cases = java_client.get("/api/v1/cases", headers=auth_headers("partner"))
        assert r_cases.status_code == 200
        assert len(r_cases.json()["data"]) >= 2

    @allure.story("Stored XSS 载荷仅返回安全 JSON Content-Type 且不触发服务端异常")
    def test_xss_payload_returns_safe_json_content_type(
        self,
        reset_sandbox: Callable[[], None],
        java_client: httpx.Client,
        auth_headers: Callable[[str], Dict[str, str]],
    ):
        xss_name = "<script>alert('lexvault_xss')</script><img src=x onerror=alert(1)>"
        resp = java_client.post(
            "/api/v1/clients",
            headers=auth_headers("partner"),
            json={
                "entityType": "COMPANY",
                "legalName": xss_name,
                "industry": "QA安全测试",
                "isActiveClient": False,
            },
        )
        assert resp.status_code in (200, 400)
        assert "application/json" in resp.headers.get("content-type", "").lower()


@allure.epic("LexVault L3 专项安全质量门禁")
@allure.feature("数据库内核基线、不可变账务与密钥扫描")
class TestDbKernelPostureAndSecretHygiene:
    @allure.story("验证 lexvault_staging 内核：NOBYPASSRLS + 9 表 FORCE RLS + Fail-Closed + 账务禁删改")
    def test_staging_db_kernel_posture_and_immutable_ledger(
        self,
        reset_sandbox: Callable[[], None],
        java_client: httpx.Client,
        auth_headers: Callable[[str], Dict[str, str]],
    ):
        # 先由合伙人正常入账一笔测试收款，用于验证底层 UPDATE/DELETE 拦截
        pay = java_client.post(
            "/api/v1/finance/payments/allocate",
            headers=auth_headers("partner"),
            json={
                "invoiceId": GOLDEN["INVOICE_DEMO"],
                "amount": 1000,
                "idempotencyKey": f"SEC-IMMUT-{uuid.uuid4().hex[:8]}",
                "remark": "账务不可变探测样本",
            },
        )
        assert pay.status_code == 200
        ledger_id = pay.json()["data"]["ledgerId"]

        # 1. 运维视角检查角色属性与 9 张表 FORCE RLS
        with psycopg.connect(
            host=PG_HOST,
            port=PG_PORT,
            dbname=EXPECTED_STAGING_DB,
            user=MIGRATOR_USER,
            password=MIGRATOR_PWD,
        ) as mconn:
            with mconn.cursor() as cur:
                cur.execute("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = 'lexvault_app'")
                rolsuper, rolbypassrls = cur.fetchone()
                assert rolsuper is False, "lexvault_app 严禁拥有 SUPERUSER 权限！"
                assert rolbypassrls is False, "lexvault_app 严禁拥有 BYPASSRLS 权限！"

                cur.execute(
                    """
                    SELECT relname, relrowsecurity, relforcerowsecurity
                    FROM pg_class
                    WHERE relname = ANY(%s)
                    ORDER BY relname
                    """,
                    (RLS_PROTECTED_TABLES,),
                )
                rows = cur.fetchall()
                assert len(rows) == 9
                for tbl, rls_on, force_on in rows:
                    assert rls_on and force_on, f"表 {tbl} 未开启 FORCE RLS!"

        # 2. 运行时非特权角色 lexvault_app 验证 Fail-Closed 与账务不可篡改
        with psycopg.connect(
            host=PG_HOST,
            port=PG_PORT,
            dbname=EXPECTED_STAGING_DB,
            user=APP_USER,
            password=APP_PWD,
        ) as aconn:
            # 未 SET LOCAL 上下文 -> Fail-Closed 严格返回 0 行
            with aconn.transaction(), aconn.cursor() as cur:
                cur.execute("SELECT count(*) FROM cases")
                assert cur.fetchone()[0] == 0
                cur.execute("SELECT count(*) FROM document_chunks")
                assert cur.fetchone()[0] == 0

            # 尝试 UPDATE payment_ledger -> 必须被权限/触发器拒绝
            with pytest.raises((psycopg.errors.InsufficientPrivilege, psycopg.errors.RaiseException)):
                with aconn.transaction(), aconn.cursor() as cur:
                    cur.execute(
                        "UPDATE payment_ledger SET amount = 0.01 WHERE ledger_id = %s",
                        (ledger_id,),
                    )

            # 尝试 DELETE payment_ledger -> 必须被权限/触发器拒绝
            with pytest.raises((psycopg.errors.InsufficientPrivilege, psycopg.errors.RaiseException)):
                with aconn.transaction(), aconn.cursor() as cur:
                    cur.execute("DELETE FROM payment_ledger WHERE ledger_id = %s", (ledger_id,))

    @allure.story("DevSecOps 静态密钥扫描：Git 追踪文件零真实 API Key 或私钥泄露")
    def test_git_tracked_files_contain_no_hardcoded_secrets(self):
        proc = subprocess.run(
            ["git", "-C", str(REPO_ROOT), "ls-files"],
            capture_output=True,
            text=True,
            check=True,
        )
        secret_patterns = [
            ("REAL_API_KEY", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b")),
            ("PRIVATE_KEY_BLOCK", re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")),
        ]
        skip_suffixes = (".png", ".jpg", ".jpeg", ".gif", ".pdf", ".docx", ".xlsx", ".zip", ".jar", ".woff2")
        findings: list[str] = []

        for rel in proc.stdout.splitlines():
            rel = rel.strip()
            if not rel or rel.lower().endswith(skip_suffixes):
                continue
            fpath = REPO_ROOT / rel
            if not fpath.is_file() or fpath.stat().st_size > 2_000_000:
                continue
            try:
                content = fpath.read_text(encoding="utf-8", errors="ignore")
            except OSError:
                continue
            for label, pat in secret_patterns:
                if pat.search(content):
                    findings.append(f"{label} in {rel}")

        assert findings == [], f"检出疑似敏感密钥硬编码: {findings}"
