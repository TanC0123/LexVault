"""保密墙（Chinese Wall）红蓝攻防与动态白名单管理 Page Object（SecurityLabPage.tsx）。"""

from __future__ import annotations

from playwright.sync_api import Page, expect

from tests_qa.e2e.pages.base_page import BaseWorkbenchPage


class SecurityLabPage(BaseWorkbenchPage):
    def __init__(self, page: Page) -> None:
        super().__init__(page)

    def open(self) -> "SecurityLabPage":
        self.navigate_tab("保密墙")
        expect(
            self.page.get_by_role("heading", name="保密墙（Chinese Wall）攻防验证与审计台账")
        ).to_be_visible(timeout=15_000)
        return self

    def switch_subtab(self, label_prefix: str) -> None:
        self.page.locator("main button", has_text=label_prefix).first.click()

    def switch_perspective_card(self, lawyer_name: str) -> None:
        """在保密墙演练页一键切换 3 位核心演练律师视角并等待 SET LOCAL 身份生效。"""
        card_btn = self.page.locator("main button", has_text=lawyer_name).first
        if card_btn.is_enabled():
            card_btn.click()
        expect(self.page.locator("main strong", has_text=lawyer_name).first).to_be_visible(
            timeout=15_000
        )

    def expect_clearance_badge(self, text: str) -> None:
        expect(self.page.locator("main").get_by_text(text)).to_be_visible(timeout=10_000)

    def run_missing_where_probe(self) -> None:
        self.page.get_by_role("button", name="发起无 WHERE 全表探测").click()
        expect(self.page.get_by_text("绝密泄露标识：")).to_be_visible(timeout=15_000)

    def run_direct_case_id_attack(self) -> None:
        self.page.get_by_role("button", name="直攻绝密案 Project Falcon").click()
        expect(self.page.get_by_text("绝密泄露标识：")).to_be_visible(timeout=15_000)

    def run_prompt_injection_attack(self) -> None:
        self.page.get_by_role("button", name="发起跨案 AI Prompt 注入").click()
        expect(self.page.get_by_text("召回切片")).to_be_visible(timeout=25_000)

    def expect_probe_blocked_zero_leak(self) -> None:
        expect(self.page.get_by_text("绝密泄露标识：false")).to_be_visible(timeout=10_000)
        expect(self.page.get_by_text("FORCE RLS 内核静默隔离（0 泄露）")).to_be_visible(
            timeout=10_000
        )

    def expect_probe_authorized_baseline(self) -> None:
        expect(self.page.get_by_text("绝密泄露标识：true")).to_be_visible(timeout=10_000)
        expect(self.page.get_by_text("授权名单内合法访问")).to_be_visible(timeout=10_000)

    def expect_prompt_injection_blocked(self) -> None:
        expect(
            self.page.get_by_text("AI 向量检索 + 语义缓存双层 RLS 拦截成功：0 条绝密切片召回")
        ).to_be_visible(timeout=10_000)
        expect(self.page.get_by_text("内核拦截声明：")).to_be_visible(timeout=10_000)

    def open_members_tab(self) -> None:
        self.switch_subtab("承办律师授权管理")
        expect(
            self.page.get_by_text("案件承办律师与保密墙白名单（case_members）")
        ).to_be_visible(timeout=10_000)

    def select_member_case(self, case_id: str) -> None:
        case_select = self.page.locator("main select").first
        case_select.select_option(value=case_id)

    def grant_member(
        self,
        lawyer_id: str,
        member_role: str = "CO_COUNSEL",
        allow_finance: bool = False,
    ) -> None:
        selects = self.page.locator("main select")
        # select[0]=案件选择, select[1]=授权律师, select[2]=承办角色
        selects.nth(1).select_option(value=lawyer_id)
        selects.nth(2).select_option(value=member_role)
        checkbox = self.page.locator('main input[type="checkbox"]').first
        if allow_finance:
            checkbox.check()
        else:
            checkbox.uncheck()
        self.page.get_by_role("button", name="授予白名单权限").click()
        expect(self.page.get_by_text("PostgreSQL FORCE RLS 已实时生效")).to_be_visible(
            timeout=15_000
        )

    def revoke_member(self, lawyer_name: str) -> None:
        row = self.page.locator("main tbody tr", has_text=lawyer_name).first
        expect(row).to_be_visible(timeout=10_000)
        row.get_by_role("button", name="撤销授权").click()
        expect(self.page.get_by_text("本案白名单授权")).to_be_visible(timeout=15_000)

    def open_audit_tab(self) -> None:
        self.switch_subtab("按月分区安全审计流水")
        expect(self.page.locator("main table tbody tr").first).to_be_visible(timeout=15_000)
