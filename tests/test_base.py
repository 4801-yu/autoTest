"""
BaseTest - 测试基础类（依赖 pytest fixture）
"""
import time
import pytest
from typing import Optional, Dict, Any
from playwright.sync_api import Page
from config.settings import settings
from config.test_config import test_config
from utils.logger import get_logger
from utils.crud.base_tester import BaseCRUDTester, create_crud_tester
from utils.crud.data_generator import data_generator
from utils.element.element_actions import ElementActions
from utils.decorators import screenshot_on_failure

logger = get_logger("TestBase")


class BaseTest:
    """测试基础类 - 所有测试类的基类"""

    # pytest fixture 注入
    page: Page
    finder: Any  # ElementFinder
    actions: Any  # ElementActions
    login_page: Any

    LOGIN_REQUIRED = False

    front_end_url = settings.front_end_url
    back_end_url = settings.back_end_url

    def setup_method(self, method):
        """每个测试方法前的设置"""
        test_name = method.__name__
        self.start_time = time.time()
        logger.info(f"开始测试: {test_name}")

        # 登录系统（可选）
        if getattr(self, "LOGIN_REQUIRED", False):
            self.login()

    def teardown_method(self, method):
        """每个测试方法后的清理"""
        test_name = method.__name__
        elapsed = time.time() - self.start_time

        # 成功截图
        if test_config.SCREENSHOT.get("on_success", True):
            self._take_screenshot(test_name)

        logger.info(f"测试完成: {test_name}，耗时: {elapsed:.2f}s")

    # ---------------- 页面操作 ----------------
    def navigate_to_home(self):
        """导航到首页"""
        try:
            self.page.goto(settings.front_end_url)
            self.page.wait_for_load_state("networkidle")
            logger.info(f"已导航到首页: {settings.front_end_url}")
        except Exception as e:
            logger.error(f"导航到首页失败: {e}")

    def navigate_to(self, menu_path: tuple):
        """导航到指定菜单页面"""
        tester = create_crud_tester(self.page, self.finder)
        success = tester.navigate_to_page(menu_path)
        if success:
            logger.info(f"已导航到: {' > '.join(menu_path)}")
        else:
            logger.error(f"导航失败: {' > '.join(menu_path)}")
        return success

    # ---------------- 登录 ----------------
    def login(self, username: str = None, password: str = None):
        """登录系统"""
        if not self.login_page:
            raise RuntimeError("login_page fixture 未注入")
        return self.login_page.login(username, password)

    # ---------------- 等待 ----------------
    def wait_for_loading(self, timeout: int = None):
        """等待页面加载完成"""
        timeout = timeout or test_config.TEST_CONFIG.get("wait_timeout", 5000)
        try:
            self.page.wait_for_selector(".el-loading-mask, .vxe-loading",
                                        state="hidden", timeout=timeout)
        except:
            pass
        # 额外等待
        self.page.wait_for_timeout(500)

    # ---------------- 断言 ----------------
    def assert_element_visible(self, selector: str, message: str = None):
        """断言元素可见"""
        if not self.finder.exists(selector):
            error_msg = message or f"元素 {selector} 不可见"
            pytest.fail(error_msg)

    def assert_element_text(self, selector: str, expected_text: str, message: str = None):
        """断言元素文本完全匹配"""
        actual_text = self.finder.get_text(selector)
        if actual_text != expected_text:
            error_msg = message or f"元素 {selector} 文本不匹配: 期望 '{expected_text}', 实际 '{actual_text}'"
            pytest.fail(error_msg)

    def assert_element_contains_text(self, selector: str, expected_text: str, message: str = None):
        """断言元素包含文本"""
        actual_text = self.finder.get_text(selector)
        if expected_text not in actual_text:
            error_msg = message or f"元素 {selector} 不包含文本 '{expected_text}', 实际 '{actual_text}'"
            pytest.fail(error_msg)

    # ---------------- 截图 ----------------
    def _take_screenshot(self, test_name: str):
        """截图"""
        try:
            screenshot_dir = settings.SCREENSHOTS_DIR
            screenshot_dir.mkdir(parents=True, exist_ok=True)
            timestamp = time.strftime("%Y%m%d_%H%M%S")
            filename = f"{test_name}_{timestamp}.png"
            path = screenshot_dir / filename
            self.page.screenshot(path=str(path), full_page=True)
            logger.info(f"截图已保存: {path}")
        except Exception as e:
            logger.error(f"截图失败: {e}")


class CRUDTest(BaseTest):
    """CRUD 测试基类 - 提供常用CRUD操作封装"""

    crud_tester: BaseCRUDTester
    actions: ElementActions

    def _get_crud_tester(self) -> BaseCRUDTester:
        if not hasattr(self, "crud_tester") or self.crud_tester is None:
            self.crud_tester = create_crud_tester(self.page, self.finder)
        return self.crud_tester

    def create_test_data(self, data_type: str):
        """根据类型生成测试数据"""
        return data_generator.generate_random_data(data_type)

    def test_create_operation(self, menu_path: tuple, test_data: Dict[str, Any]):
        """执行新增操作"""
        if menu_path:
            self.navigate_to(menu_path)

        create_labels = ["新增", "添加", "新建", "创建"]
        if not any(self.actions.click_button(label) for label in create_labels):
            return "skip", "未找到新增按钮", {}

        if not self.finder.wait_for_dialog():
            return "failed", "未弹出新增表单", {}

        filled_data = {}
        for field, value in test_data.items():
            actual_value = self.actions.fill_field_by_label(field, value)
            if actual_value is not None:
                filled_data[field] = actual_value

        submit_labels = ["确定", "保存", "提交"]
        if not any(self.actions.click_button(label) for label in submit_labels):
            return "failed", "未找到提交按钮", {"filled_data": filled_data}

        success = self.finder.check_success_message()
        if success:
            return "success", "新增成功", {"filled_data": filled_data}

        error_msg = self.finder.get_validation_error()
        return "failed", error_msg or "新增失败，未检测到成功提示", {"filled_data": filled_data}
