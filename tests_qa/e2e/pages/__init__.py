"""Page Object Model (POM) classes for LexVault L4 Playwright E2E suite."""

from tests_qa.e2e.pages.base_page import BaseWorkbenchPage
from tests_qa.e2e.pages.benchmarks_page import BenchmarksPage
from tests_qa.e2e.pages.case_workspace_page import CaseWorkspacePage
from tests_qa.e2e.pages.finance_page import FinancePage
from tests_qa.e2e.pages.login_page import LoginPage
from tests_qa.e2e.pages.security_lab_page import SecurityLabPage

__all__ = [
    "BaseWorkbenchPage",
    "BenchmarksPage",
    "CaseWorkspacePage",
    "FinancePage",
    "LoginPage",
    "SecurityLabPage",
]
