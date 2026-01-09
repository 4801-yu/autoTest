"""
pytest 配置文件 - 定义夹具和钩子
"""
import pytest
from typing import Generator, Dict, Any
from playwright.sync_api import Page, BrowserContext, Error as PlaywrightError
from config.settings import settings
from config.test_config import test_config
from utils.browser.browser_manager import SyncBrowserManager
from utils.element.element_finder import create_element_finder, ElementFinder
from utils.element.element_actions import ElementActions
from tests.pages.login_page import LoginPage
from utils.logger import get_logger

import json
import re
import time

logger = get_logger("conftest")


def _sanitize_filename(name: str) -> str:
    """生成安全的文件名，兼容 Windows 路径规则。"""
    return re.sub(r'[<>:"/\\\\|?*\\[\\]]', "_", name)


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
def finder(page) -> ElementFinder:
    """元素查找器夹具"""
    return create_element_finder(page)


@pytest.fixture(scope="function")
def actions(page, finder) -> ElementActions:
    """元素操作夹具"""
    return ElementActions(page, finder)


@pytest.fixture(scope="function")
def login_page(page, finder) -> LoginPage:
    """登录页面夹具"""
    return LoginPage(page, finder)


@pytest.fixture(scope="function", autouse=True)
def inject_page_objects(request, page, finder, actions, login_page):
    """为类测试注入页面对象"""
    if request.cls is not None:
        request.cls.page = page
        request.cls.finder = finder
        request.cls.actions = actions
        request.cls.login_page = login_page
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
    test_name = _sanitize_filename(request.node.name)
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
            screenshot_dir = settings.SCREENSHOTS_DIR
            screenshot_dir.mkdir(parents=True, exist_ok=True)

            timestamp = time.strftime("%Y%m%d_%H%M%S")
            filename = f"{test_name}_{timestamp}.png"
            screenshot_path = screenshot_dir / filename

            page.screenshot(path=str(screenshot_path), full_page=True)
            logger.info(f"测试失败截图: {screenshot_path}")
        except Exception as e:
            logger.error(f"截图失败: {e}")

    logger.info(f"测试完成: {test_name}")


@pytest.hookimpl(tryfirst=True, hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """获取测试结果"""
    # 执行所有其他钩子以获取报告对象
    outcome = yield
    rep = outcome.get_result()

    # 将报告对象附加到测试节点
    setattr(item, f"rep_{rep.when}", rep)

    if rep.when == "call" and rep.failed:
        try:
            results_dir = settings.RESULTS_DIR / "failures"
            results_dir.mkdir(parents=True, exist_ok=True)
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            safe_name = _sanitize_filename(item.nodeid.replace("/", "_").replace("::", "__"))
            data = {
                "nodeid": item.nodeid,
                "when": rep.when,
                "outcome": rep.outcome,
                "longrepr": str(rep.longrepr),
                "timestamp": timestamp,
            }

            page = item.funcargs.get("page")
            screenshot_path = None
            if page is not None and test_config.SCREENSHOT.get("on_failure", True):
                screenshot_dir = settings.SCREENSHOTS_DIR
                screenshot_dir.mkdir(parents=True, exist_ok=True)
                screenshot_path = screenshot_dir / f"{safe_name}_{timestamp}.png"
                page.screenshot(path=str(screenshot_path), full_page=True)
                data["screenshot"] = str(screenshot_path)

            out_file = results_dir / f"{safe_name}_{timestamp}.json"
            out_file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            logger.info(f"失败信息已保存: {out_file}")
        except Exception as e:
            logger.error(f"保存失败信息异常: {e}")
