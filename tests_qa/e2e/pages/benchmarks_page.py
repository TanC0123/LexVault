"""系统评测与 Exp 5 质量门禁看板 Page Object（BenchmarksPage.tsx）。"""

from __future__ import annotations

from playwright.sync_api import Page, expect

from tests_qa.e2e.pages.base_page import BaseWorkbenchPage


class BenchmarksPage(BaseWorkbenchPage):
    def __init__(self, page: Page) -> None:
        super().__init__(page)

    def open(self) -> "BenchmarksPage":
        self.navigate_tab("系统评测")
        expect(
            self.page.get_by_role("heading", name="PostgreSQL 17 多模引擎压测与评测中心")
        ).to_be_visible(timeout=15_000)
        return self

    def select_exp_tab(self, label_prefix: str) -> None:
        self.page.locator("main button", has_text=label_prefix).first.click()

    def open_exp4(self) -> None:
        self.select_exp_tab("实验 4 · RLS 红蓝攻防回放")
        expect(self.page.get_by_text("内核安全基线核验")).to_be_visible(timeout=15_000)

    def open_exp5(self) -> None:
        self.select_exp_tab("实验 5 · 软件测试与 AI 质量门禁")
        expect(self.page.get_by_text("测试口径声明：")).to_be_visible(timeout=15_000)

    def expect_exp5_gate_artifacts_rendered(self) -> None:
        main = self.page.locator("main")
        expect(main.get_by_text("ALL QUALITY GATES PASS")).to_be_visible(timeout=10_000)
        expect(main.get_by_text("本机 WSL2 Staging 全隔离单机环回实测")).to_be_visible()
        expect(
            main.get_by_text("双模式 AI Evals：离线 60 题门禁 + DeepSeek LLM-as-a-Judge")
        ).to_be_visible()
        expect(
            main.get_by_text("Grafana k6 性能 SLO 与财务并发 P95 延迟（3 轮实测均值）")
        ).to_be_visible()
        expect(main.get_by_text("四层质量奖杯（Testing Trophy）")).to_be_visible()
        expect(main.get_by_text("L4 · Playwright E2E 关键业务旅程")).to_be_visible()
        expect(main.get_by_text("OWASP API & LLM 自动化安全门禁")).to_be_visible()
        expect(main.get_by_text("0 越权泄露")).to_be_visible()
        expect(main.get_by_text("0 串号")).to_be_visible()
        expect(main.get_by_text("k6 财务并发防重与红冲防错账（3 轮）")).to_be_visible()
        expect(main.get_by_text("0 错账 · 100% 守恒")).to_be_visible()
        expect(
            main.get_by_text("真实缺陷发现与修复闭环台账（自动化扫雷真实检出）")
        ).to_be_visible()

        # 确认两张 ECharts 面板均已渲染出非零尺寸 canvas
        canvases = main.locator("canvas")
        expect(canvases.first).to_be_visible(timeout=10_000)
        assert canvases.count() >= 2, f"期望 Exp 5 至少渲染 2 张 ECharts 图表，实际={canvases.count()}"

        # 确认 BUG-001 ~ BUG-007 闭环台账全部在表格中呈现
        for bug_id in ("BUG-001", "BUG-002", "BUG-003", "BUG-004", "BUG-005", "BUG-006", "BUG-007"):
            expect(main.locator("tbody tr", has_text=bug_id).first).to_be_visible()
