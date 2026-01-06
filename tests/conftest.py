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

logger = get_logger("conftest")


@pytest.fixture(scope="session")
def browser_manager():
    """浏览器管理器夹具（会话级别）"""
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
    page.set_default_timeout(settings.TEST_CONFIG.get("timeout", 30000))
    page.set_default_navigation_timeout(settings.TEST_CONFIG.get("timeout", 30000))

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
    from utils.crud.data_generator import data_generator

    return {
        "user": data_generator.generate_user_data(),
        "product": data_generator.generate_product_data(),
        "order": data_generator.generate_order_data(),
    }


@pytest.fixture(scope="function")
def crud_tester(page, finder):
    """CRUD测试器夹具"""
    from utils.crud.base_tester import create_crud_tester
    return create_crud_tester(page, finder)


@pytest.fixture(scope="function", autouse=True)
def setup_test(request, page):
    """测试设置（自动使用）"""
    # 记录测试开始
    test_name = request.node.name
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
            import time
            from pathlib import Path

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


# 自定义命令行选项
def pytest_addoption(parser):
    """添加自定义命令行选项"""
    parser.addoption(
        "--env",
        action="store",
        default="dev",
        help="测试环境: dev, test, prod"
    )
    parser.addoption(
        "--headless",
        action="store_true",
        default=False,
        help="是否无头模式运行"
    )
    parser.addoption(
        "--slow-mo",
        action="store",
        default="0",
        help="操作延迟（毫秒）"
    )
    parser.addoption(
        "--capture-screenshot",
        action="store_true",
        default=False,
        help="是否启用截图"
    )
    parser.addoption(
        "--retry",
        action="store",
        default="2",
        help="失败重试次数"
    )


@pytest.fixture(scope="session", autouse=True)
def setup_environment(request):
    """设置测试环境"""
    env = request.config.getoption("--env")
    headless = request.config.getoption("--headless")
    slow_mo = int(request.config.getoption("--slow-mo"))
    screenshot = request.config.getoption("--capture-screenshot")
    retry = int(request.config.getoption("--retry"))

    # 更新配置
    settings.ENV = env
    settings.BROWSER_CONFIG["headless"] = headless
    settings.BROWSER_CONFIG["slow_mo"] = slow_mo

    test_config.SCREENSHOT["on_failure"] = screenshot
    test_config.SCREENSHOT["on_success"] = screenshot
    settings.TEST_CONFIG["retry_count"] = retry

    logger.info(f"测试环境设置: env={env}, headless={headless}, "
                f"slow_mo={slow_mo}, screenshot={screenshot}, retry={retry}")
