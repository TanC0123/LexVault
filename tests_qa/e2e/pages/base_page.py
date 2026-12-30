"""工作台通用基类 Page Object：封装顶部导航、当前律师身份校验、一键复原与退出登录。"""

from __future__ import annotations

from playwright.sync_api import Page, expect

from tests_qa.conftest import WEB_BASE_URL


class BaseWorkbenchPage:
    def __init__(self, page: Page) -> None:
        self.page = page
        self.base_url = WEB_BASE_URL

    def navigate_tab(self, tab_title: str) -> None:
        """通过桌面主导航栏切换模块页签。"""
        nav = self.page.get_by_role("navigation", name="主业务导航")
        expect(nav).to_be_visible()
        nav.get_by_role("button", name=tab_title, exact=True).click()

    def expect_logged_in_actor(self, full_name: str, role_text: str | None = None) -> None:
        """断言顶部右上角账号按钮展示预期执业律师姓名（及可选职级）。"""
        header = self.page.locator("header")
        expect(header).to_contain_text(full_name)
        if role_text:
            expect(header).to_contain_text(role_text)

    def click_topbar_reset_sandbox(self) -> None:
        """点击顶部工具栏「复原数据」并等待绿色复原提示横幅出现。"""
        self.page.locator("header").get_by_role("button", name="复原数据").click()
        expect(self.page.get_by_text("已复原至初始金标准演练数据")).to_be_visible(timeout=15_000)

    def open_account_dropdown(self) -> None:
        """展开右上角律师账号下拉菜单。"""
        # 顶栏右侧下拉触发器包含律师姓名和邮箱所在菜单
        account_trigger = self.page.locator("header .relative > button").first
        account_trigger.click()
        expect(self.page.get_by_text("RLS 已激活")).to_be_visible()

    def logout(self) -> None:
        """从顶部账号菜单安全退出登录。"""
        self.open_account_dropdown()
        self.page.get_by_role("button", name="退出登录").click()
