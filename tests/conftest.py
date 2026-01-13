"""
pytest 配置文件 - 定义夹具和钩子
"""
import html as html_lib
import logging
import os
import pytest
from typing import Generator, Dict, Any, List, Tuple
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

import time

from py.xml import html
from pytest_html import extras

if os.name == "nt":
    os.environ.setdefault("PYTHONUTF8", "1")

logger = get_logger("conftest")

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
        pytest.skip(f"Playwright 浏览器未安装或不可用: {exc}")
    yield manager
    manager.stop()


@pytest.fixture(scope="function")
def browser_context(browser_manager) -> BrowserContext:
    """浏览器上下文夹具（函数级别）"""
    context = browser_manager.create_context()
    yield context
    context.close()


@pytest.fixture(scope="function")
def page(browser_context) -> Page:
    """页面夹具（函数级别）"""
    page = browser_context.new_page()

    # 设置默认超时
    page.set_default_timeout(test_config.TEST_CONFIG.get("timeout", 30000))
    page.set_default_navigation_timeout(test_config.TEST_CONFIG.get("timeout", 30000))

    yield page

    # 关闭页面
    page.close()


@pytest.fixture(scope="function")
def report_ctx(request):
    """pytest-html 报告上下文"""
    return get_report_context(request.node)


@pytest.fixture(scope="function")
def probe(page) -> CapabilityProbe:
    """能力探测夹具"""
    return CapabilityProbe(page)


@pytest.fixture(scope="function")
def finder(page, probe, report_ctx) -> ElementFinder:
    """元素查找器夹具"""
    return ElementFinder(page, probe, report=report_ctx)


@pytest.fixture(scope="function")
def waiter(page, finder, probe, report_ctx) -> Waiter:
    """等待器夹具"""
    return Waiter(page, finder, probe, report=report_ctx)


@pytest.fixture(scope="function")
def form_utils(page, finder, waiter, probe, report_ctx) -> FormUtils:
    """表单工具夹具"""
    return FormUtils(page, finder, waiter, probe, report=report_ctx)


@pytest.fixture(scope="function")
def notification(page, finder, waiter, report_ctx) -> Notification:
    """通知工具夹具"""
    return Notification(page, finder, waiter, report=report_ctx)


@pytest.fixture(scope="function")
def dialog_utils(page, finder, waiter, form_utils, probe, notification, report_ctx) -> DialogUtils:
    """弹窗工具夹具"""
    return DialogUtils(page, finder, waiter, form_utils, probe, notification, report=report_ctx)


@pytest.fixture(scope="function")
def table_utils(page, finder, waiter, probe, report_ctx) -> TableUtils:
    """表格工具夹具"""
    return TableUtils(page, finder, waiter, probe, report=report_ctx)


@pytest.fixture(scope="function")
def query_panel(page, finder, waiter, form_utils, probe, report_ctx) -> QueryPanel:
    """查询面板夹具"""
    return QueryPanel(page, finder, waiter, form_utils, probe, report=report_ctx)


@pytest.fixture(scope="function")
def login_page(page, finder) -> LoginPage:
    """登录页面夹具"""
    return LoginPage(page, finder)


@pytest.fixture(scope="function", autouse=True)
def inject_page_objects(
    request,
    page,
    finder,
    waiter,
    form_utils,
    dialog_utils,
    table_utils,
    query_panel,
    notification,
    login_page,
    report_ctx,
):
    """为类测试注入页面对象"""
    if request.cls is not None:
        request.cls.page = page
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
def logged_in_page(page, finder, login_page):
    """已登录的页面夹具"""
    # 登录系统
    success, message = login_page.login()
    if not success:
        pytest.fail(f"登录失败: {message}")

    yield page


@pytest.fixture(scope="session")
def test_data() -> Dict[str, Any]:
    """测试数据夹具"""
    from utils.data.data_generator import data_generator

    return {
        "user": data_generator.generate_user_data(),
        "product": data_generator.generate_product_data(),
        "order": data_generator.generate_order_data(),
    }


@pytest.fixture(scope="function", autouse=True)
def setup_test(request, page):
    """测试设置（自动使用）"""
    # 记录测试开始
    test_name = sanitize_filename(request.node.name)
    logger.info(f"开始测试: {test_name}")

    # 导航到首页
    try:
        page.goto(settings.front_end_url)
        page.wait_for_load_state("networkidle")
    except Exception as e:
        logger.warning(f"导航到首页失败: {e}")

    yield

    # 测试结束处理
    # 截图（如果测试失败）
    if request.node.rep_call.failed and test_config.SCREENSHOT.get("on_failure", True):
        try:
            ctx = get_report_context(request.node)
            ctx.ensure_artifacts_dir()

            timestamp = time.strftime("%Y%m%d_%H%M%S")
            filename = f"screenshot_{timestamp}.png"
            screenshot_path = ctx.artifacts_dir / filename

            page.screenshot(path=str(screenshot_path), full_page=True)
            ctx.add_artifact(screenshot_path)
            logger.info(f"测试失败截图: {screenshot_path}")
        except Exception as e:
            logger.error(f"截图失败: {e}")

    logger.info(f"测试完成: {test_name}")




def pytest_html_report_title(report):
    report.title = test_config.REPORT.get("report_title", "自动化测试报告")


def _user_properties_to_dict(user_properties: List[Tuple[str, str]]) -> Dict[str, str]:
    return {key: value for key, value in user_properties}


def pytest_html_results_table_header(cells):
    cells.insert(2, html.th("PATH"))
    cells.insert(3, html.th("QUERY"))
    cells.insert(4, html.th("ACTIONS"))
    cells.insert(5, html.th("ARTIFACTS"))
    cells.insert(6, html.th("DATA"))
    cells.insert(7, html.th("FIELDS"))


def pytest_html_results_table_row(report, cells):
    props = _user_properties_to_dict(getattr(report, "user_properties", []))
    display_name = props.get("DISPLAY_NAME", "") or props.get("PATH", "")
    nodeid = decode_escaped_unicode(report.nodeid)
    cells[1] = html.td(html_lib.escape(nodeid))
    cells.insert(2, html.td(html_lib.escape(display_name)))
    cells.insert(3, html.td(html_lib.escape(props.get("QUERY", ""))))
    cells.insert(4, html.td(html_lib.escape(props.get("ACTIONS", ""))))
    cells.insert(5, html.td(html_lib.escape(props.get("ARTIFACTS", ""))))
    cells.insert(6, html.td(html_lib.escape(props.get("DATA", ""))))
    cells.insert(7, html.td(html_lib.escape(props.get("FIELDS", ""))))


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    setattr(item, f"rep_{rep.when}", rep)

    if rep.when != "call":
        return

    ctx = get_report_context(item)
    if rep.failed:
        ctx.add_error(str(rep.longrepr))
        page = item.funcargs.get("page")
        if page is not None and test_config.SCREENSHOT.get("on_failure", True):
            try:
                ctx.ensure_artifacts_dir()
                timestamp = time.strftime("%Y%m%d_%H%M%S")
                screenshot_path = ctx.artifacts_dir / f"screenshot_{timestamp}.png"
                page.screenshot(path=str(screenshot_path), full_page=True)
                ctx.add_artifact(screenshot_path)
            except Exception as e:
                logger.error(f"截图失败: {e}")

    ctx.finalize()
    ctx.write_context()

    if not hasattr(rep, "user_properties"):
        rep.user_properties = []
    rep.user_properties.extend(ctx.to_user_properties())

    details_html = ctx.to_html_details()
    rep.extra = getattr(rep, "extra", [])
    if details_html:
        rep.extra.append(extras.html(details_html))
