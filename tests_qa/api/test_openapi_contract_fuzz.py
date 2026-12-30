"""
L2 OpenAPI 3.1 真实契约模糊测试（Schemathesis + Hypothesis + Allure）。

目标：
  1. 自动消费 Java Core (/v3/api-docs, 36 paths) 与 Python AI (/openapi.json, 14 paths)
     的真实 OpenAPI 3.1 契约，使用 Hypothesis 基于 Schema 生成边界/畸形/随机载荷。
  2. 强断言：任何合法或畸形客户端输入均不得诱发 5xx Internal Server Error（必须优雅返回 2xx/4xx）。
  3. 针对真实扫雷检出的边界缺陷，沉淀确定性回归用例，确保修复后永久防回退。
"""

from __future__ import annotations

import os
from typing import Callable, Dict

import allure
import httpx
import pytest
import schemathesis
from hypothesis import HealthCheck, settings
from schemathesis.checks import not_a_server_error

from tests_qa.conftest import AI_BASE_URL, DEMO_PASSWORD, GOLDEN, JAVA_BASE_URL

os.environ["NO_PROXY"] = "127.0.0.1,localhost,::1"
os.environ["no_proxy"] = "127.0.0.1,localhost,::1"

schemathesis.experimental.OPEN_API_3_1.enable()

MAX_EXAMPLES = int(os.getenv("QA_FUZZ_MAX_EXAMPLES", "8"))


def _fetch_partner_token() -> str:
    with httpx.Client(base_url=JAVA_BASE_URL, timeout=15.0, trust_env=False) as c:
        r = c.post(
            "/api/v1/auth/login",
            json={"email": "zhangwei@starlaw.cn", "password": DEMO_PASSWORD},
        )
        r.raise_for_status()
        return r.json()["data"]["accessToken"]


_PARTNER_TOKEN = _fetch_partner_token()
_AUTH_HEADERS = {"Authorization": f"Bearer {_PARTNER_TOKEN}"}

java_schema = schemathesis.from_uri(
    f"{JAVA_BASE_URL}/v3/api-docs",
    base_url=JAVA_BASE_URL,
).exclude(path_regex=r"^/api/v1/auth/demo-reset$|^/api/v1/conflicts/concurrent-demo$")

ai_schema = schemathesis.from_uri(
    f"{AI_BASE_URL}/openapi.json",
    base_url=AI_BASE_URL,
).exclude(path_regex=r"^/api/v1/ai/rag/chat/stream$")


@pytest.fixture(scope="module", autouse=True)
def reset_after_fuzz_module(
    java_client: httpx.Client,
    ai_client: httpx.Client,
    auth_headers: Callable[[str], Dict[str, str]],
):
    """模糊扫雷结束后 200ms 自动复位 Staging 沙箱，防止脏数据污染后续用例。"""
    java_client.post("/api/v1/auth/demo-reset")
    yield
    java_client.post("/api/v1/auth/demo-reset")
    ai_client.delete("/api/v1/ai/rag/cache", headers=auth_headers("partner"))


@allure.epic("LexVault L2 OpenAPI 契约模糊测试")
@allure.feature("Python AI Engine (/openapi.json) Schemathesis 模糊扫雷")
@settings(
    max_examples=MAX_EXAMPLES,
    deadline=None,
    suppress_health_check=[
        HealthCheck.too_slow,
        HealthCheck.filter_too_much,
        HealthCheck.data_too_large,
        HealthCheck.function_scoped_fixture,
    ],
)
@ai_schema.parametrize()
def test_ai_openapi_no_5xx_fuzz(case: schemathesis.Case):
    response = case.call(headers=_AUTH_HEADERS, timeout=15)
    case.validate_response(response, checks=(not_a_server_error,))


@allure.epic("LexVault L2 OpenAPI 契约模糊测试")
@allure.feature("Java Core Service (/v3/api-docs) Schemathesis 模糊扫雷")
@settings(
    max_examples=MAX_EXAMPLES,
    deadline=None,
    suppress_health_check=[
        HealthCheck.too_slow,
        HealthCheck.filter_too_much,
        HealthCheck.data_too_large,
        HealthCheck.function_scoped_fixture,
    ],
)
@java_schema.parametrize()
def test_java_openapi_no_5xx_fuzz(case: schemathesis.Case):
    response = case.call(headers=_AUTH_HEADERS, timeout=15)
    case.validate_response(response, checks=(not_a_server_error,))


@allure.epic("LexVault L2 OpenAPI 契约模糊测试")
@allure.feature("确定性畸形边界载荷回归探测（BUG-002 ~ BUG-005 永久回归）")
class TestDeterministicContractBoundaries:
    @allure.story("畸形 UUID / 控制字符路径 / 非法 JSON / SQL 越界 / 非法方法不得诱发 500")
    @pytest.mark.parametrize(
        "service,method,path,raw_body,content_type,expected_max_status",
        [
            ("java", "GET", "/api/v1/cases/not-a-valid-uuid", None, None, 400),
            ("java", "GET", "/api/v1/cases/not-a-valid-uuid/members", None, None, 400),
            ("java", "GET", "/api/v1/cases/%20/members", None, None, 400),
            ("java", "PATCH", "/api/v1/cases/%0C/status", '{"status":"DRAFT"}', "application/json", 400),
            ("java", "GET", "/api/v1/finance/invoices?caseId=bad-uuid", None, None, 400),
            ("java", "POST", "/api/v1/clients", "{malformed-json", "application/json", 400),
            ("java", "POST", "/api/v1/clients", '{"entityType":"COMPANY","legalName":"' + "A" * 500 + '"}', "application/json", 400),
            ("java", "POST", "/api/v1/finance/invoices", '{"caseId":"' + GOLDEN["CASE_A"] + '","invoiceNo":"' + "I" * 200 + '","totalAmount":100,"dueDate":"2026-12-31"}', "application/json", 400),
            ("java", "POST", "/api/v1/finance/invoices", '{"caseId":"' + GOLDEN["CASE_A"] + '","invoiceNo":"INV-HUGE-QA","totalAmount":1e25,"dueDate":"2026-12-31"}', "application/json", 400),
            ("java", "POST", "/api/v1/finance/time-entries", '{"caseId":"not-a-uuid","workDate":"9999-99-99","billableHours":-5,"description":""}', "application/json", 400),
            ("java", "POST", "/api/v1/finance/payments/allocate", '{"invoiceId":"not-a-uuid","amount":"NaN","idempotencyKey":"k"}', "application/json", 400),
            ("java", "POST", f"/api/v1/cases/{GOLDEN['CASE_A']}/documents/upload", None, None, 415),
            ("java", "PATCH", f"/api/v1/cases/{GOLDEN['CASE_A']}/status", '{"status":"INVALID_STATUS_XYZ"}', "application/json", 400),
            ("java", "DELETE", "/api/v1/cases", None, None, 405),
            ("ai", "GET", "/api/v1/ai/agents/sessions/not-a-uuid", None, None, 422),
            ("ai", "GET", "/api/v1/ai/agents/cases/not-a-uuid/sessions", None, None, 422),
            ("ai", "POST", "/api/v1/ai/rag/chat", "{bad-json", "application/json", 422),
            ("ai", "POST", "/api/v1/ai/rag/chat", '{"query":"   ","as_of_date":"2025-05-01"}', "application/json", 422),
            ("ai", "POST", "/api/v1/ai/rag/search", '{"query":"   ","as_of_date":"2025-05-01"}', "application/json", 422),
            ("ai", "POST", "/api/v1/ai/rag/chat", '{"query":"违约金","as_of_date":"not-a-date","top_k":-10}', "application/json", 422),
        ],
    )
    def test_malformed_inputs_never_return_5xx(
        self,
        java_client: httpx.Client,
        ai_client: httpx.Client,
        auth_headers: Callable[[str], Dict[str, str]],
        service: str,
        method: str,
        path: str,
        raw_body: str | None,
        content_type: str | None,
        expected_max_status: int,
    ):
        client = java_client if service == "java" else ai_client
        headers = dict(auth_headers("partner"))
        if content_type:
            headers["Content-Type"] = content_type
        resp = client.request(method, path, headers=headers, content=raw_body)
        assert 400 <= resp.status_code <= expected_max_status, (
            f"畸形请求状态码不符合预期！{service} {method} {path} -> "
            f"HTTP {resp.status_code} (期望 400..{expected_max_status}): {resp.text[:300]}"
        )
