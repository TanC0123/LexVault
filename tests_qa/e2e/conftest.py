"""
LexVault L4 Playwright E2E 公共夹具与失败 Trace Viewer 自动挂载 Allure 钩子。

核心能力：
  1. Staging 双重隔离守卫：同时校验 Web 前端 (15173) 可达且经由 Vite 代理访问的 AI 服务
     绑定的是 lexvault_staging + Redis DB 1，绝不触碰主栈 18080/8000/5173。
  2. 多角色 BrowserContext 真隔离工厂：每次调用 create_context(label) 均独立创建
     BrowserContext（独立 localStorage / Cookie / JWT），并自动开启 Playwright Tracing
     （screenshots + snapshots + sources）与浏览器 console/pageerror 监听。
  3. 失败自动挂 Allure：通过 pytest_runtest_makereport 捕获任意测试失败，自动将每个打开页面的
     全页 PNG 截图、Playwright Trace Viewer 压缩包（.zip）及浏览器控制台错误日志挂入 Allure 报告。
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Iterator

import allure
import httpx
import pytest
from playwright.sync_api import Browser, BrowserContext, Page

from tests_qa.conftest import (
    DEMO_PASSWORD,
    EXPECTED_STAGING_DB,
    EXPECTED_STAGING_REDIS_DB,
    ROLE_ACCOUNTS,
    WEB_BASE_URL,
)
from tests_qa.e2e.pages.login_page import LoginPage

TRACE_DIR = Path(__file__).resolve().parents[1] / "traces"
KEEP_PASS_TRACES = os.getenv("QA_KEEP_PASS_TRACES", "0") == "1"


@dataclass
class TrackedContext:
    label: str
    context: BrowserContext
    pages: list[Page] = field(default_factory=list)
    console_errors: list[str] = field(default_factory=list)
    page_errors: list[str] = field(default_factory=list)


def _slugify(text: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", text).strip("_")[:100] or "e2e_test"


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item: pytest.Item, call: pytest.CallInfo):
    """记录 setup/call/teardown 阶段执行结果，供 E2E 夹具卸载时触发失败 Trace 与截图挂载。"""
    outcome = yield
    rep = outcome.get_result()
    setattr(item, f"rep_{rep.when}", rep)


@pytest.fixture(scope="session")
def browser_type_launch_args(browser_type_launch_args: dict) -> dict:
    """强制无头 Chromium 绕过宿主机代理，确保 127.0.0.1:15173 稳定直连。"""
    existing_args = list(browser_type_launch_args.get("args", []))
    for flag in ("--no-proxy-server", "--disable-dev-shm-usage"):
        if flag not in existing_args:
            existing_args.append(flag)
    return {
        **browser_type_launch_args,
        "headless": True,
        "args": existing_args,
    }


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args: dict) -> dict:
    """桌面 1440×900 视口（保证 xl 顶栏主导航与 ECharts 完整渲染）。"""
    return {
        **browser_context_args,
        "viewport": {"width": 1440, "height": 900},
        "locale": "zh-CN",
        "ignore_https_errors": True,
    }


@pytest.fixture(scope="session", autouse=True)
def verify_staging_web_ready() -> None:
    """校验 Staging 前端 (15173) 存活且其 Vite 代理确实指向 lexvault_staging + Redis DB 1。"""
    with httpx.Client(base_url=WEB_BASE_URL, timeout=15.0, trust_env=False) as web:
        root_resp = web.get("/")
        assert root_resp.status_code == 200, (
            f"Staging 前端 {WEB_BASE_URL} 不可用: {root_resp.status_code}"
        )
        proxied_ai = web.get("/api/v1/ai/health")
        assert proxied_ai.status_code == 200, (
            f"Staging 前端代理 /api/v1/ai/health 异常: {proxied_ai.status_code} {proxied_ai.text}"
        )
        data = proxied_ai.json().get("data", {})
        assert data.get("postgres_db") == EXPECTED_STAGING_DB, (
            f"Staging 前端代理指向错误数据库: {data.get('postgres_db')} (期望 {EXPECTED_STAGING_DB})"
        )
        assert int(data.get("redis_db", -1)) == EXPECTED_STAGING_REDIS_DB, (
            f"Staging 前端代理指向错误 Redis DB: {data.get('redis_db')} (期望 {EXPECTED_STAGING_REDIS_DB})"
        )


@pytest.fixture(scope="function")
def e2e_context_factory(
    browser: Browser,
    browser_context_args: dict,
    request: pytest.FixtureRequest,
) -> Iterator[Callable[[str], tuple[BrowserContext, Page]]]:
    """
    创建带 Tracing 与错误监听的隔离 BrowserContext。
    同一测试内可多次调用以并发模拟多角色（如张伟 + 李敏）完全隔离的浏览器会话。
    """
    tracked_list: list[TrackedContext] = []

    def _create(label: str = "primary") -> tuple[BrowserContext, Page]:
        ctx = browser.new_context(**browser_context_args)
        ctx.set_default_timeout(15_000)
        ctx.set_default_navigation_timeout(20_000)
        ctx.tracing.start(screenshots=True, snapshots=True, sources=True)

        tracked = TrackedContext(label=label, context=ctx)
        page = ctx.new_page()
        tracked.pages.append(page)

        page.on(
            "console",
            lambda msg: tracked.console_errors.append(f"[{msg.type}] {msg.text}")
            if msg.type == "error"
            else None,
        )
        page.on("pageerror", lambda exc: tracked.page_errors.append(str(exc)))
        ctx.on("page", lambda p: tracked.pages.append(p))

        tracked_list.append(tracked)
        return ctx, page

    yield _create

    rep_setup = getattr(request.node, "rep_setup", None)
    rep_call = getattr(request.node, "rep_call", None)
    failed = bool((rep_setup and rep_setup.failed) or (rep_call and rep_call.failed))
    node_slug = _slugify(request.node.name)

    for tracked in tracked_list:
        safe_label = _slugify(tracked.label)
        try:
            if failed:
                for idx, page in enumerate(tracked.pages):
                    if not page.is_closed():
                        try:
                            png = page.screenshot(full_page=True)
                            allure.attach(
                                png,
                                name=f"failure-screenshot-{safe_label}-{idx}",
                                attachment_type=allure.attachment_type.PNG,
                            )
                        except Exception as exc:  # pragma: no cover - defensive cleanup
                            allure.attach(
                                f"screenshot failed: {exc}",
                                name=f"failure-screenshot-error-{safe_label}-{idx}",
                                attachment_type=allure.attachment_type.TEXT,
                            )

                TRACE_DIR.mkdir(parents=True, exist_ok=True)
                trace_path = TRACE_DIR / f"{node_slug}__{safe_label}.zip"
                tracked.context.tracing.stop(path=str(trace_path))
                allure.attach.file(
                    str(trace_path),
                    name=f"playwright-trace-{safe_label}.zip",
                    extension="zip",
                )

                diag_lines = [
                    f"Context label: {tracked.label}",
                    "Open URLs: "
                    + ", ".join(p.url for p in tracked.pages if not p.is_closed()),
                    f"Page errors ({len(tracked.page_errors)}):",
                    *tracked.page_errors,
                    f"Console errors ({len(tracked.console_errors)}):",
                    *tracked.console_errors,
                ]
                allure.attach(
                    "\n".join(diag_lines),
                    name=f"browser-diagnostics-{safe_label}.txt",
                    attachment_type=allure.attachment_type.TEXT,
                )
            elif KEEP_PASS_TRACES:
                TRACE_DIR.mkdir(parents=True, exist_ok=True)
                trace_path = TRACE_DIR / f"pass__{node_slug}__{safe_label}.zip"
                tracked.context.tracing.stop(path=str(trace_path))
            else:
                tracked.context.tracing.stop()
        finally:
            tracked.context.close()


@pytest.fixture(scope="function")
def e2e_page(
    e2e_context_factory: Callable[[str], tuple[BrowserContext, Page]],
) -> Page:
    """单角色测试的默认独立页面夹具。"""
    _, page = e2e_context_factory("primary")
    return page


@pytest.fixture(scope="function")
def login_as_role(
    e2e_context_factory: Callable[[str], tuple[BrowserContext, Page]],
) -> Callable[[str], Page]:
    """
    多角色隔离登录辅助夹具：
      每次调用 login_as_role('partner' | 'associate' | 'risk_officer')
      都会分配全新的 BrowserContext，经真实登录页签发 JWT 并进入工作台。
    """

    def _open(role_key: str) -> Page:
        assert role_key in ROLE_ACCOUNTS, f"未知角色标识: {role_key}"
        _, page = e2e_context_factory(role_key)
        login_page = LoginPage(page)
        login_page.open()
        login_page.login(ROLE_ACCOUNTS[role_key]["email"], DEMO_PASSWORD)
        login_page.wait_for_workbench()
        return page

    return _open
