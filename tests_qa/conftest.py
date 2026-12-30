"""
LexVault QA 全栈测试公共夹具（强制隔离至 Staging 环境）。

隔离铁律：
  - 默认直连 Staging 端口（Java 18081 / Python 18001 / Web 15173）
  - 会话启动即强校验 /api/v1/ai/health 返回 postgres_db == lexvault_staging 且 redis_db == 1
  - 所有 httpx 客户端显式设置 trust_env=False，避免宿主机代理劫持 127.0.0.1 回环请求
  - 提供 3 黄金角色 JWT 夹具与 sp_reset_demo_sandbox() 200ms 幂等复位钩子
"""

from __future__ import annotations

import os
from typing import Callable, Dict

import httpx
import pytest

JAVA_BASE_URL = os.getenv("QA_JAVA_BASE_URL", "http://127.0.0.1:18081").rstrip("/")
AI_BASE_URL = os.getenv("QA_AI_BASE_URL", "http://127.0.0.1:18001").rstrip("/")
WEB_BASE_URL = os.getenv("QA_WEB_BASE_URL", "http://127.0.0.1:15173").rstrip("/")
EXPECTED_STAGING_DB = os.getenv("QA_EXPECTED_POSTGRES_DB", "lexvault_staging")
EXPECTED_STAGING_REDIS_DB = int(os.getenv("QA_EXPECTED_REDIS_DB", "1"))

DEMO_PASSWORD = os.getenv("QA_DEMO_PASSWORD", "LexVault@2026")

GOLDEN = {
    "FIRM_ID": "11111111-1111-1111-1111-111111111111",
    "ZHANG_WEI": "22222222-2222-2222-2222-222222222201",
    "LI_MIN": "22222222-2222-2222-2222-222222222202",
    "WANG_COMPLIANCE": "22222222-2222-2222-2222-222222222203",
    "ENTITY_XINGHE": "33333333-3333-3333-3333-333333333301",
    "ENTITY_XINGHE_ROBOT": "33333333-3333-3333-3333-333333333302",
    "ENTITY_HONGYUAN": "33333333-3333-3333-3333-333333333303",
    "ENTITY_LANJING": "33333333-3333-3333-3333-333333333304",
    "ENTITY_YUNDIAN": "33333333-3333-3333-3333-333333333305",
    "ENTITY_CHENXI": "33333333-3333-3333-3333-333333333308",
    "ENTITY_DINGSHENG": "33333333-3333-3333-3333-333333333309",
    "CASE_A": "44444444-4444-4444-4444-444444444401",
    "CASE_B_SECRET": "44444444-4444-4444-4444-444444444402",
    "INVOICE_DEMO": "88888888-8888-8888-8888-888888888801",
}

ROLE_ACCOUNTS = {
    "partner": {"email": "zhangwei@starlaw.cn", "lawyer_id": GOLDEN["ZHANG_WEI"], "role": "PARTNER"},
    "associate": {"email": "limin@starlaw.cn", "lawyer_id": GOLDEN["LI_MIN"], "role": "ASSOCIATE"},
    "risk_officer": {
        "email": "wangcompliance@starlaw.cn",
        "lawyer_id": GOLDEN["WANG_COMPLIANCE"],
        "role": "RISK_OFFICER",
    },
}


@pytest.fixture(scope="session")
def java_client() -> httpx.Client:
    with httpx.Client(base_url=JAVA_BASE_URL, timeout=20.0, trust_env=False) as client:
        yield client


@pytest.fixture(scope="session")
def ai_client() -> httpx.Client:
    with httpx.Client(base_url=AI_BASE_URL, timeout=30.0, trust_env=False) as client:
        yield client


@pytest.fixture(scope="session", autouse=True)
def verify_staging_isolation(java_client: httpx.Client, ai_client: httpx.Client) -> None:
    """强制校验测试目标必须是完全隔离的 Staging 环境，绝不触碰主栈数据库。"""
    java_health = java_client.get("/actuator/health")
    assert java_health.status_code == 200, f"Staging Java 不可用: {java_health.status_code} {java_health.text}"

    ai_health = ai_client.get("/api/v1/ai/health")
    assert ai_health.status_code == 200, f"Staging AI 不可用: {ai_health.status_code} {ai_health.text}"
    payload = ai_health.json()
    assert payload.get("success") is True, f"Staging AI 健康状态异常: {payload}"
    data = payload["data"]
    assert data.get("postgres_db") == EXPECTED_STAGING_DB, (
        f"隔离校验失败：期望 postgres_db={EXPECTED_STAGING_DB}，实际={data.get('postgres_db')}，已中止防止污染主库！"
    )
    assert int(data.get("redis_db", -1)) == EXPECTED_STAGING_REDIS_DB, (
        f"隔离校验失败：期望 redis_db={EXPECTED_STAGING_REDIS_DB}，实际={data.get('redis_db')}！"
    )


@pytest.fixture(scope="session")
def role_tokens(java_client: httpx.Client) -> Dict[str, str]:
    """通过真实 /api/v1/auth/login 获取三类角色的正式 JWT。"""
    tokens: Dict[str, str] = {}
    for key, info in ROLE_ACCOUNTS.items():
        resp = java_client.post(
            "/api/v1/auth/login",
            json={"email": info["email"], "password": DEMO_PASSWORD},
        )
        assert resp.status_code == 200, f"{key} 登录失败: {resp.status_code} {resp.text}"
        body = resp.json()
        assert body.get("success") is True
        tokens[key] = body["data"]["accessToken"]
    return tokens


@pytest.fixture(scope="session")
def auth_headers(role_tokens: Dict[str, str]) -> Callable[[str], Dict[str, str]]:
    def _build(role_key: str) -> Dict[str, str]:
        return {"Authorization": f"Bearer {role_tokens[role_key]}"}

    return _build


@pytest.fixture(scope="function")
def reset_sandbox(
    java_client: httpx.Client,
    ai_client: httpx.Client,
    auth_headers: Callable[[str], Dict[str, str]],
) -> Callable[[], None]:
    """200ms 幂等复位 Staging 演示集（sp_reset_demo_sandbox）并清空 Staging Redis 语义缓存。"""

    def _reset() -> None:
        r = java_client.post("/api/v1/auth/demo-reset")
        assert r.status_code == 200, f"Staging sandbox reset failed: {r.status_code} {r.text}"
        ai_client.delete("/api/v1/ai/rag/cache", headers=auth_headers("partner"))

    _reset()
    yield _reset
    _reset()
