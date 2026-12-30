"""红冲财务与合伙人经营 KPI Page Object（FinancePage.tsx）。"""

from __future__ import annotations

from playwright.sync_api import Page, expect

from tests_qa.e2e.pages.base_page import BaseWorkbenchPage


class FinancePage(BaseWorkbenchPage):
    def __init__(self, page: Page) -> None:
        super().__init__(page)

    def open(self) -> "FinancePage":
        self.navigate_tab("红冲财务")
        expect(
            self.page.get_by_role("heading", name="不可变红冲账务与合伙人经营看板")
        ).to_be_visible(timeout=15_000)
        return self

    def switch_subtab(self, label_prefix: str) -> None:
        self.page.locator("main button", has_text=label_prefix).first.click()

    def open_allocate_modal(self, invoice_no: str) -> None:
        row = self.page.locator("main tbody tr", has_text=invoice_no).first
        expect(row).to_be_visible(timeout=15_000)
        row.get_by_role("button", name="收款核销").click()
        expect(self.page.get_by_text(f"收款核销 · {invoice_no}")).to_be_visible(timeout=10_000)

    def trigger_overpay_guard_in_open_modal(self) -> None:
        self.page.get_by_role("button", name="测试超额拦截 (409)").click()
        self.page.get_by_role("button", name="确认核销入账").click()
        # 校验前端展示红色错误告警条
        error_notice = self.page.locator("main div.text-\\[\\#C81E1E\\]").first
        expect(error_notice).to_be_visible(timeout=15_000)

    def close_modal(self) -> None:
        self.page.get_by_role("button", name="取消").click()

    def allocate_payment(
        self,
        invoice_no: str,
        amount: str,
        idempotency_key: str,
        remark: str = "Playwright E2E 对公收款核销",
    ) -> None:
        self.open_allocate_modal(invoice_no)
        form = self.page.locator("form").last
        form.locator('input[type="number"]').fill(amount)
        text_inputs = form.locator('input:not([type="number"])')
        text_inputs.nth(0).fill(idempotency_key)
        text_inputs.nth(1).fill(remark)
        form.get_by_role("button", name="确认核销入账").click()
        expect(self.page.get_by_text("收款核销成功")).to_be_visible(timeout=15_000)

    def expect_invoice_status(self, invoice_no: str, status_text: str) -> None:
        row = self.page.locator("main tbody tr", has_text=invoice_no).first
        expect(row).to_contain_text(status_text, timeout=15_000)

    def reverse_receipt_by_idempotency_key(self, idempotency_key: str, reason: str) -> None:
        self.switch_subtab("不可变流水与红冲")
        row = self.page.locator("main tbody tr", has_text=idempotency_key).first
        expect(row).to_be_visible(timeout=15_000)
        row.get_by_role("button", name="错账红冲").click()
        expect(self.page.get_by_text("执行不可变财务红冲")).to_be_visible(timeout=10_000)
        form = self.page.locator("form").last
        form.locator("textarea").fill(reason)
        form.get_by_role("button", name="确认执行红冲").click()
        expect(self.page.get_by_text("红冲凭证已生成")).to_be_visible(timeout=15_000)
        # 原收款流水永久保留且标记已红冲冲正，同时新增红冲凭证
        expect(self.page.locator("main tbody tr", has_text=idempotency_key).first).to_contain_text(
            "已红冲冲正"
        )
        expect(self.page.locator("main tbody", has_text="红冲凭证")).to_be_visible()

    def open_kpi_tab_and_expect_charts(self) -> None:
        self.switch_subtab("合伙人经营 KPI")
        expect(self.page.get_by_text("各律师合同创收 / 已开票 / 已回款对比")).to_be_visible(
            timeout=10_000
        )
        expect(self.page.get_by_text("mv_firm_kpi_summary", exact=True)).to_be_visible()
        expect(self.page.locator("main canvas").first).to_be_visible(timeout=10_000)
