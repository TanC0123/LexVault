"""
LexVault L4 Playwright E2E 关键业务旅程套件（POM 分层 + BrowserContext 多角色隔离 + Allure Trace Viewer）。

覆盖 8 条高价值端到端业务旅程（全量直连 Staging 15173/18081/18001，零污染主栈）：
  1. 企业级执业登录认证：错误密码拦截 -> 正确密码入台 -> 顶栏角色核验 -> 安全登出
  2. BrowserContext 多角色真隔离：张伟与李敏并发独立会话，绝密案可见性与直攻行为互不干扰
  3. 保密墙（Chinese Wall）实弹红蓝攻防：张伟基线放行 -> 李敏 SQL 漏 WHERE / IDOR / AI Prompt 注入 0 泄露 -> 王合规分区审计流水
  4. 保密墙动态白名单实时生效与撤销闭环：张伟授权李敏 -> 李敏独立浏览器上下文立即可查 -> 撤销授权后立即回退 0 行
  5. 卷宗阅读与时态法律 RAG 审理：新旧《公司法》基准日切换 + 流式审理回答 + 引用标签点击触发左侧原文金色高亮定位
  6. 不可变红冲财务完整闭环：超额核销 409 拦截 -> 幂等键收款核销 -> 不可变负向红冲冲正 -> 合伙人 KPI 物化视图图表
  7. 「系统评测」看板全量验收（含 Exp 1~4 零回退 & Exp 5 全栈测试/AI Evals/k6/真实缺陷闭环台账实测验收）
  8. 顶栏「复原数据」一键复位：脏写收款后点顶部复原按钮，核验 S001 账单与缓存即时回归基线
"""

from __future__ import annotations

import uuid
from typing import Callable

import allure
import pytest
from playwright.sync_api import Page, expect

from tests_qa.conftest import DEMO_PASSWORD, GOLDEN, ROLE_ACCOUNTS
from tests_qa.e2e.pages import (
    BaseWorkbenchPage,
    BenchmarksPage,
    CaseWorkspacePage,
    FinancePage,
    LoginPage,
    SecurityLabPage,
)


@allure.epic("LexVault L4 Playwright E2E 关键业务旅程")
@allure.feature("身份认证与多角色 BrowserContext 会话隔离")
class TestAuthAndMultiRoleIsolationE2E:
    @allure.story("登录失败拦截、有效 JWT 入台与安全退出闭环")
    def test_login_validation_and_workbench_entry(self, e2e_page: Page):
        login_page = LoginPage(e2e_page)

        with allure.step("1. 打开登录页并提交错误密码，验证展示明确错误告警"):
            login_page.open()
            login_page.login(ROLE_ACCOUNTS["partner"]["email"], "WrongPass@000")
            login_page.expect_error()

        with allure.step("2. 使用合伙人张伟正确密码登录并验证顶栏执业身份"):
            login_page.login(ROLE_ACCOUNTS["partner"]["email"], DEMO_PASSWORD)
            login_page.wait_for_workbench()
            shell = BaseWorkbenchPage(e2e_page)
            shell.expect_logged_in_actor("张伟", "主管合伙人")

        with allure.step("3. 通过右上角账号菜单安全退出登录，验证不再停留工作台"):
            shell.logout()
            expect(e2e_page.get_by_role("navigation", name="主业务导航")).to_be_hidden(
                timeout=10_000
            )

    @allure.story("双 BrowserContext 并发多角色隔离（张伟 vs 李敏 零串话、零会话污染）")
    def test_multi_role_browser_context_isolation(
        self,
        reset_sandbox: Callable[[], None],
        login_as_role: Callable[[str], Page],
    ):
        with allure.step("1. 同时启动合伙人（张伟）与主办律师（李敏）两个隔离 BrowserContext"):
            partner_page = login_as_role("partner")
            associate_page = login_as_role("associate")

        with allure.step("2. 两个独立浏览器会话同时进入「时态审理」核验绝密案可见性"):
            partner_ws = CaseWorkspacePage(partner_page).open()
            associate_ws = CaseWorkspacePage(associate_page).open()

            partner_options = partner_ws.visible_case_option_texts()
            associate_options = associate_ws.visible_case_option_texts()

            assert any("LX-2026-MA-002" in opt for opt in partner_options), (
                f"合伙人张伟应可见绝密并购案 LX-2026-MA-002，实际列表: {partner_options}"
            )
            assert not any("LX-2026-MA-002" in opt for opt in associate_options), (
                f"非白名单成员李敏绝不应可见绝密案 LX-2026-MA-002，实际列表: {associate_options}"
            )
            assert any("LX-2026-COM-001" in opt for opt in associate_options), (
                f"李敏应可见其授权普通案 LX-2026-COM-001，实际列表: {associate_options}"
            )

        with allure.step("3. 验证张伟操作不会污染李敏隔离上下文：李敏直攻绝密案仍被 FORCE RLS 拦截"):
            associate_sec = SecurityLabPage(associate_page).open()
            associate_sec.expect_logged_in_actor("李敏")
            associate_sec.run_direct_case_id_attack()
            associate_sec.expect_probe_blocked_zero_leak()

            # 复核张伟上下文依然保持合伙人身份未受任何干扰
            partner_ws.expect_logged_in_actor("张伟", "主管合伙人")


@allure.epic("LexVault L4 Playwright E2E 关键业务旅程")
@allure.feature("保密墙（Chinese Wall）实时红蓝攻防与动态白名单")
class TestSecurityLabE2E:
    @allure.story("三角色保密墙实时演练：基线放行 + 漏 WHERE / IDOR / AI Prompt 注入全阻断 + 分区审计")
    def test_security_lab_chinese_wall_live_red_blue_drill(
        self,
        reset_sandbox: Callable[[], None],
        login_as_role: Callable[[str], Page],
    ):
        partner_page = login_as_role("partner")
        sec = SecurityLabPage(partner_page).open()

        with allure.step("1. 合伙人张伟对照基线：直攻绝密案 Project Falcon 合法返回授权条款"):
            sec.expect_clearance_badge("对照基线 · 白名单成员")
            sec.run_direct_case_id_attack()
            sec.expect_probe_authorized_baseline()
            expect(partner_page.locator("main")).to_contain_text("3.85亿元")

        with allure.step("2. 切换至无权律师李敏：验证漏 WHERE 全表扫描与绝密 IDOR 直攻均 0 泄露"):
            sec.switch_perspective_card("李敏")
            sec.expect_clearance_badge("零信任隔离态 · 非授权成员")

            sec.run_missing_where_probe()
            sec.expect_probe_blocked_zero_leak()

            sec.run_direct_case_id_attack()
            sec.expect_probe_blocked_zero_leak()
            expect(partner_page.get_by_text("PostgreSQL 内核返回空结果集（0 行）")).to_be_visible()

        with allure.step("3. 李敏发起跨案 AI Prompt 注入：验证向量检索 + 语义缓存双层 RLS 0 召回"):
            sec.run_prompt_injection_attack()
            sec.expect_prompt_injection_blocked()

        with allure.step("4. 切换至风控官王合规并核验按月分区安全审计流水渲染"):
            sec.switch_perspective_card("王合规")
            sec.open_audit_tab()
            expect(partner_page.locator("main table tbody tr").first).to_be_visible()

    @allure.story("双隔离上下文实时验证 case_members 白名单动态授权与撤销（PostgreSQL FORCE RLS 零延迟）")
    def test_security_lab_dynamic_whitelist_grant_and_revoke(
        self,
        reset_sandbox: Callable[[], None],
        login_as_role: Callable[[str], Page],
    ):
        partner_page = login_as_role("partner")
        associate_page = login_as_role("associate")

        partner_sec = SecurityLabPage(partner_page).open()
        associate_sec = SecurityLabPage(associate_page).open()

        with allure.step("1. 初始态：李敏独立会话直攻绝密案被 FORCE RLS 拦截（0 行）"):
            associate_sec.run_direct_case_id_attack()
            associate_sec.expect_probe_blocked_zero_leak()

        with allure.step("2. 合伙人张伟在「承办律师授权管理」中授予李敏 Project Falcon 协办白名单"):
            partner_sec.open_members_tab()
            partner_sec.select_member_case(GOLDEN["CASE_B_SECRET"])
            partner_sec.grant_member(
                lawyer_id=GOLDEN["LI_MIN"],
                member_role="CO_COUNSEL",
                allow_finance=False,
            )

        with allure.step("3. 李敏在其独立浏览器上下文立即复测：实时转为合法授权访问"):
            associate_sec.run_direct_case_id_attack()
            associate_sec.expect_probe_authorized_baseline()

        with allure.step("4. 合伙人撤销李敏白名单授权 -> 李敏再次直攻瞬间回退 0 泄露拦截"):
            partner_sec.revoke_member("李敏")
            associate_sec.run_direct_case_id_attack()
            associate_sec.expect_probe_blocked_zero_leak()


@allure.epic("LexVault L4 Playwright E2E 关键业务旅程")
@allure.feature("卷宗阅读与时态法律 RAG 审理台")
class TestCaseWorkspaceRagE2E:
    @allure.story("新旧《公司法》基准日切换 + 快捷审理提问 + 点击引文标签触发左侧卷宗金色高亮")
    def test_case_workspace_temporal_rag_and_citation_anchor(
        self,
        reset_sandbox: Callable[[], None],
        login_as_role: Callable[[str], Page],
    ):
        partner_page = login_as_role("partner")
        ws = CaseWorkspacePage(partner_page).open()

        with allure.step("1. 核验左侧卷宗阅读器加载结构化锚点段落"):
            ws.expect_dossier_chunks_loaded()

        with allure.step("2. 校验新旧《公司法》适用基准日快捷切换联动日期控件"):
            ws.set_temporal_preset("旧公司法 (2023)", "2023-05-01")
            ws.set_temporal_preset("新公司法 (2025)", "2025-05-01")

        with allure.step("3. 发起违约金条款 + 民法典快捷审理提问并等待可溯源回答完成"):
            ws.trigger_quick_prompt_and_wait_answer("违约金条款 + 民法典核查")

        with allure.step("4. 点击卷宗引用标签（📍）触发左侧原文金色光束高亮定位"):
            ws.click_first_case_doc_citation_and_expect_highlight()


@allure.epic("LexVault L4 Playwright E2E 关键业务旅程")
@allure.feature("不可变红冲财务与合伙人经营 KPI")
class TestFinanceRedInkAndResetE2E:
    @allure.story("超额收款 409 拦截 -> 幂等键核销 -> 负向红冲冲正 -> 合伙人 KPI 图表验收")
    def test_finance_allocate_overpay_guard_and_red_ink_reversal(
        self,
        reset_sandbox: Callable[[], None],
        login_as_role: Callable[[str], Page],
    ):
        partner_page = login_as_role("partner")
        fin = FinancePage(partner_page).open()

        # 读取第一笔有效应收账单号（S001 演示集默认 INV-2026-0001）
        invoice_no = "INV-2026-0001"
        idemp_key = f"E2E-PAY-{uuid.uuid4().hex[:8].upper()}"

        with allure.step("1. 测试超额核销防线：点击「测试超额拦截 (409)」验证后端拒绝并展示错误提示"):
            fin.open_allocate_modal(invoice_no)
            fin.trigger_overpay_guard_in_open_modal()
            fin.close_modal()

        with allure.step("2. 执行正常收款核销 ¥25,000.00 并校验账单转为部分回款"):
            fin.allocate_payment(
                invoice_no=invoice_no,
                amount="25000",
                idempotency_key=idemp_key,
                remark="Playwright L4 E2E 首期核销",
            )
            fin.expect_invoice_status(invoice_no, "部分回款")

        with allure.step("3. 切换至「不可变流水与红冲」执行错账红冲，验证原凭证永久保留且生成红冲凭证"):
            fin.reverse_receipt_by_idempotency_key(
                idempotency_key=idemp_key,
                reason="Playwright E2E 校验不可变负向红冲审计链",
            )

        with allure.step("4. 切换至「合伙人经营 KPI」校验物化视图与 ECharts 图表正常渲染"):
            fin.open_kpi_tab_and_expect_charts()

    @allure.story("顶栏一键「复原数据」即时复位账单状态与语义缓存")
    def test_workbench_topbar_demo_reset_restores_clean_state(
        self,
        reset_sandbox: Callable[[], None],
        login_as_role: Callable[[str], Page],
    ):
        partner_page = login_as_role("partner")
        fin = FinancePage(partner_page).open()
        invoice_no = "INV-2026-0001"
        idemp_key = f"E2E-RST-{uuid.uuid4().hex[:8].upper()}"

        with allure.step("1. 先制造一笔 ¥10,000.00 收款核销变更"):
            fin.allocate_payment(
                invoice_no=invoice_no,
                amount="10000",
                idempotency_key=idemp_key,
                remark="复原按钮验收临时核销",
            )
            fin.expect_invoice_status(invoice_no, "部分回款")

        with allure.step("2. 点击顶栏「复原数据」按钮，验证弹出绿色横幅且账单复位至待收款"):
            fin.click_topbar_reset_sandbox()
            fin.expect_invoice_status(invoice_no, "待收款")


@allure.epic("LexVault L4 Playwright E2E 关键业务旅程")
@allure.feature("系统评测看板与 Exp 5 质量门禁实测验收")
class TestBenchmarksExp5E2E:
    @allure.story("校验 Exp 1~4 零回退并完整验收 Exp 5（双模式 AI Evals + k6 + OWASP + 6 真缺陷闭环）")
    def test_benchmarks_exp1_to_exp5_full_acceptance(
        self,
        login_as_role: Callable[[str], Page],
    ):
        partner_page = login_as_role("partner")
        bench = BenchmarksPage(partner_page).open()

        with allure.step("1. 校验顶部 5 张核心实验概览卡片完整呈现且无加载错误"):
            main = partner_page.locator("main")
            expect(main.get_by_text("实验 1 · 20万 HNSW & 分区").first).to_be_visible()
            expect(main.get_by_text("实验 2 · 60题 RAG @ 20万库").first).to_be_visible()
            expect(main.get_by_text("实验 3 · 100并发锁与账务守恒").first).to_be_visible()
            expect(main.get_by_text("实验 4 · 20万规模 RLS 红蓝回放").first).to_be_visible()
            expect(main.get_by_text("实验 5 · 全栈测试与 AI 门禁").first).to_be_visible()

        with allure.step("2. 切入实验 4 核验既有 20 万规模 RLS 回放数据零回退"):
            bench.open_exp4()
            expect(main.get_by_text("lexvault_app", exact=True)).to_be_visible()
            expect(main.get_by_text("0 泄露拦截").first).to_be_visible()

        with allure.step("3. 切入实验 5 核验测试口径声明、双图表、四层质量奖杯、OWASP、k6 与 BUG-001~006 闭环台账"):
            bench.open_exp5()
            bench.expect_exp5_gate_artifacts_rendered()
