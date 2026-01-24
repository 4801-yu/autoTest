"""
conftest.py（最终形态）

职责边界：
- 提供 page/browser fixtures
- 构造并注入 ui_utils 的唯一入口对象：
  CapabilityProbe / ElementFinder / Waiter / FormUtils / DialogUtils / QueryPanel / TableUtils / Notification / ReportContext
- 失败截图与报告落地：唯一入口 pytest_runtest_makereport
- pytest-html 展示增强：插入 PATH/QUERY/ACTIONS/ARTIFACTS/DATA/FIELDS 等列（健壮性保护）

禁止项：
- 不再每用例强制 goto 首页（由 BaseTest.navigate_to / 用例自行控制）
- 不在其他地方重复失败截图（仅 makereport 做）
"""

import html as html_lib
import logging
import os
import time
from typing import Dict, Any, List, Tuple

import pytest
from playwright.sync_api import Page, BrowserContext, Error as PlaywrightError

from config.settings import settings
from config.test_config import test_config
from utils.browser.browser_manager import SyncBrowserManager
from utils.element.element_finder import ElementFinder
from utils.ui import CapabilityProbe, DialogUtils, FormUtils, Notification, QueryPanel, TableUtils, Waiter
from tests.pages.login_page import LoginPage
from utils.logger import get_logger
from utils.paths import sanitize_filename
from utils.helpers import decode_escaped_unicode
from utils.reports.report_context import get_report_context

from pytest_html import extras

if os.name == "nt":
    os.environ.setdefault("PYTHONUTF8", "1")

logger = get_logger("conftest")


class _Html:
    @staticmethod
    def th(content: str) -> str:
        return f"<th>{content}</th>"

    @staticmethod
    def td(content: str) -> str:
        return f"<td>{content}</td>"


html = _Html()

# 确保 FileHandler 编码为 utf-8（Windows 兼容）
for handler in logging.getLogger().handlers:
    if isinstance(handler, logging.FileHandler):
        handler.setFormatter(handler.formatter)
        handler.encoding = "utf-8"


@pytest.fixture(scope="session")
def browser_manager():
    manager = SyncBrowserManager()
    try:
        manager.start()
    except PlaywrightError as exc:
        pytest.skip(f"Playwright 浏览器不可用: {exc}")
    yield manager
    manager.stop()


@pytest.fixture(scope="function")
def browser_context(browser_manager) -> BrowserContext:
    context = browser_manager.create_context()
    yield context
    context.close()


@pytest.fixture(scope="function")
def page(browser_context) -> Page:
    p = browser_context.new_page()
    timeout = test_config.TEST_CONFIG.get("timeout", 30000)
    p.set_default_timeout(timeout)
    p.set_default_navigation_timeout(timeout)
    yield p
    p.close()


@pytest.fixture(scope="function")
def report_ctx(request):
    return get_report_context(request.node)


@pytest.fixture(scope="function")
def probe(page) -> CapabilityProbe:
    return CapabilityProbe(page)


@pytest.fixture(scope="function")
def finder(page, probe, report_ctx) -> ElementFinder:
    return ElementFinder(page, probe, report=report_ctx)


@pytest.fixture(scope="function")
def waiter(page, finder, probe, report_ctx) -> Waiter:
    return Waiter(page, finder, probe, report=report_ctx)


@pytest.fixture(scope="function")
def form_utils(page, finder, waiter, probe, report_ctx) -> FormUtils:
    return FormUtils(page, finder, waiter, probe, report=report_ctx)


@pytest.fixture(scope="function")
def notification(page, finder, waiter, report_ctx) -> Notification:
    return Notification(page, finder, waiter, report=report_ctx)


@pytest.fixture(scope="function")
def dialog_utils(page, finder, waiter, form_utils, probe, notification, report_ctx) -> DialogUtils:
    return DialogUtils(page, finder, waiter, form_utils, probe, notification, report=report_ctx)


@pytest.fixture(scope="function")
def table_utils(page, finder, waiter, probe, report_ctx) -> TableUtils:
    return TableUtils(page, finder, waiter, probe, report=report_ctx)


@pytest.fixture(scope="function")
def query_panel(page, finder, waiter, form_utils, probe, report_ctx) -> QueryPanel:
    return QueryPanel(page, finder, waiter, form_utils, probe, report=report_ctx)


@pytest.fixture(scope="function")
def login_page(page, finder) -> LoginPage:
    return LoginPage(page, finder)


@pytest.fixture(scope="function", autouse=True)
def inject_page_objects(request):
    """
    class-based tests 注入对象（最终形态入口）。

    注意：仅在 request.cls 存在时才拉起浏览器相关 fixture，
    以便纯逻辑单测可以在无浏览器环境下执行。
    """
    if request.cls is not None:
        page = request.getfixturevalue("page")
        probe = request.getfixturevalue("probe")
        finder = request.getfixturevalue("finder")
        waiter = request.getfixturevalue("waiter")
        form_utils = request.getfixturevalue("form_utils")
        dialog_utils = request.getfixturevalue("dialog_utils")
        table_utils = request.getfixturevalue("table_utils")
        query_panel = request.getfixturevalue("query_panel")
        notification = request.getfixturevalue("notification")
        login_page = request.getfixturevalue("login_page")
        report_ctx = request.getfixturevalue("report_ctx")

        request.cls.page = page
        request.cls.probe = probe
        request.cls.finder = finder
        request.cls.waiter = waiter
        request.cls.form_utils = form_utils
        request.cls.dialog_utils = dialog_utils
        request.cls.table_utils = table_utils
        request.cls.query_panel = query_panel
        request.cls.notification = notification
        request.cls.login_page = login_page
        request.cls.report_ctx = report_ctx
    yield


@pytest.fixture(scope="function")
def logged_in_page(page, login_page):
    success, message = login_page.login()
    if not success:
        pytest.fail(f"登录失败: {message}")
    yield page


@pytest.fixture(scope="function", autouse=True)
def setup_test(request):
    """
    自动 fixture：只记录日志，不做强制 goto，不做失败截图。
    """
    test_name = sanitize_filename(request.node.name)
    logger.info(f"开始测试: {test_name}")
    yield
    logger.info(f"测试完成: {test_name}")


# ---------------- pytest-html 展示增强 ----------------
def pytest_html_report_title(report):
    report.title = test_config.REPORT.get("report_title", "自动化测试报告")


def _user_properties_to_dict(user_properties: List[Tuple[str, str]]) -> Dict[str, str]:
    return {key: value for key, value in user_properties}


def pytest_html_results_table_header(cells):
    # 健壮性：只有 cells 足够长才插入
    if len(cells) >= 2:
        cells.insert(2, html.th("PATH"))
        cells.insert(3, html.th("QUERY"))
        cells.insert(4, html.th("ACTION"))
        cells.insert(5, html.th("ARTIFACTS"))
        cells.insert(6, html.th("DATA"))
        cells.insert(7, html.th("FIELDS"))
        cells.insert(8, html.th("STAGES"))


def pytest_html_results_table_row(report, cells):
    if len(cells) < 2:
        return

    props = _user_properties_to_dict(getattr(report, "user_properties", []))
    nodeid = decode_escaped_unicode(report.nodeid)

    # TEST 列展示 nodeid（路径）
    cells[1] = html.td(html_lib.escape(nodeid))

    # 插入扩展列（结构满足才插）
    if len(cells) >= 2:
        cells.insert(2, html.td(html_lib.escape(props.get("PATH", ""))))
        cells.insert(3, html.td(html_lib.escape(props.get("QUERY", ""))))
        cells.insert(4, html.td(html_lib.escape(props.get("ACTION", ""))))
        cells.insert(5, html.td(html_lib.escape(props.get("ARTIFACTS", ""))))
        cells.insert(6, html.td(html_lib.escape(props.get("DATA", ""))))
        cells.insert(7, html.td(html_lib.escape(props.get("FIELDS", ""))))
        cells.insert(8, html.td(html_lib.escape(props.get("STAGES", ""))))


# ---------------- 失败截图 + ReportContext 落地（唯一入口） ----------------
@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    setattr(item, f"rep_{rep.when}", rep)

    if rep.when != "call":
        return

    ctx = get_report_context(item)

    if rep.failed:
        # 记录失败信息
        try:
            ctx.add_error(str(rep.longrepr))
        except Exception:
            pass

        # 失败截图（唯一入口）
        page = item.funcargs.get("page")
        if page is not None and test_config.SCREENSHOT.get("on_failure", True):
            try:
                ts = time.strftime("%Y%m%d_%H%M%S")
                label = "失败截图"
                screenshot_path = ctx.artifact_filename(label=label, ext="png", timestamp=ts)
                ctx.ensure_artifacts_dir()
                page.screenshot(path=str(screenshot_path), full_page=True)
                ctx.add_artifact(screenshot_path, kind="failure_screenshot", label=label, meta={"when": rep.when})
            except Exception as exc:
                logger.error(f"失败截图写入失败: {exc}")

    # ctx 落地与 pytest-html user_properties 注入（必须 try，避免 hook 影响主流程）
    try:
        ctx.finalize()
        ctx.write_context()
    except Exception as exc:
        logger.error(f"ReportContext finalize/write_context 失败: {exc}")

    if not hasattr(rep, "user_properties"):
        rep.user_properties = []
    try:
        rep.user_properties.extend(ctx.to_user_properties())
    except Exception:
        pass

    details_html = ""
    try:
        details_html = ctx.to_html_details()
    except Exception:
        details_html = ""

    rep.extra = getattr(rep, "extra", [])
    if details_html:
        rep.extra.append(extras.html(details_html))
