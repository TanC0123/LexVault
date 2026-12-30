"""卷宗阅读与时态法律 RAG 审理台 Page Object（CaseWorkspacePage.tsx）。"""

from __future__ import annotations

from playwright.sync_api import Page, expect

from tests_qa.e2e.pages.base_page import BaseWorkbenchPage


class CaseWorkspacePage(BaseWorkbenchPage):
    def __init__(self, page: Page) -> None:
        super().__init__(page)

    def open(self) -> "CaseWorkspacePage":
        self.navigate_tab("时态审理")
        expect(
            self.page.get_by_role("heading", name="卷宗阅读与时态法律 RAG 审理台")
        ).to_be_visible(timeout=15_000)
        return self

    def visible_case_option_texts(self) -> list[str]:
        select = self.page.locator("main select").first
        expect(select).to_be_visible(timeout=10_000)
        # 等待案件列表加载完成（至少出现 1 个选项）
        expect(select.locator("option").first).to_be_attached(timeout=10_000)
        return select.locator("option").all_inner_texts()

    def expect_dossier_chunks_loaded(self) -> None:
        expect(self.page.locator("[data-chunk-anchor]").first).to_be_visible(timeout=15_000)

    def set_temporal_preset(self, button_label: str, expected_date: str) -> None:
        self.page.get_by_role("button", name=button_label, exact=True).click()
        expect(self.page.locator('main input[type="date"]')).to_have_value(expected_date)

    def trigger_quick_prompt_and_wait_answer(self, prompt_title: str) -> None:
        self.page.locator("main button", has_text=prompt_title).first.click()
        # 等待流式输出完成（底部元数据栏出现「已核验引用」）
        expect(self.page.get_by_text("已核验引用")).to_be_visible(timeout=30_000)

    def click_first_case_doc_citation_and_expect_highlight(self) -> None:
        doc_citation_btn = self.page.locator("main button", has_text="📍").first
        expect(doc_citation_btn).to_be_visible(timeout=10_000)
        doc_citation_btn.click()
        expect(self.page.locator("[data-chunk-anchor].citation-highlight-active")).to_be_visible(
            timeout=10_000
        )
