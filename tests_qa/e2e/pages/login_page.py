"""登录页 Page Object（LoginView.tsx）。"""

from __future__ import annotations

from playwright.sync_api import Page, expect

from tests_qa.conftest import WEB_BASE_URL


class LoginPage:
    def __init__(self, page: Page) -> None:
        self.page = page
        self.url = f"{WEB_BASE_URL}/#login"

    def open(self) -> "LoginPage":
        self.page.goto(self.url, wait_until="domcontentloaded")
        expect(self.page.get_by_role("heading", name="登录您的执业账号")).to_be_visible(timeout=15_000)
        return self

    def login(self, email: str, password: str) -> None:
        self.page.locator('input[type="email"]').fill(email)
        self.page.locator('input[type="password"]').fill(password)
        self.page.get_by_role("button", name="登录执业工作台").click()

    def wait_for_workbench(self) -> None:
        expect(self.page.get_by_role("navigation", name="主业务导航")).to_be_visible(timeout=15_000)

    def expect_error(self, text_fragment: str | None = None) -> None:
        error_box = self.page.locator("div.text-\\[\\#C81E1E\\]").first
        expect(error_box).to_be_visible(timeout=10_000)
        if text_fragment:
            expect(error_box).to_contain_text(text_fragment)

    def quick_switch_login(self, lawyer_name: str) -> None:
        """展开答辩评委快捷切换抽屉并点击目标律师。"""
        drawer_btn = self.page.get_by_role("button", name="答辩评委快捷切换通道")
        drawer_btn.click()
        self.page.locator("main button", has_text=lawyer_name).first.click()
        self.wait_for_workbench()
