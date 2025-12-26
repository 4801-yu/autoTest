"""
测试基础类 - 所有测试类的基类
"""
import time
import pytest
from typing import Optional, Dict, Any
from playwright.sync_api import Page
from config.settings import settings
from config.test_config import test_config
from utils.logger import get_logger
from utils.browser.browser_manager import SyncBrowserManager
from utils.element.element_finder import ElementFinder, create_element_finder
from utils.element.element_actions import ElementActions, create_element_actions
from utils.crud.base_tester import BaseCRUDTester
from utils.decorators import screenshot_on_failure

logger = get_logger("TestBase")


class BaseTest:
    """测试基础类 - 所有测试类的基类"""

    def setup_method(self, method):
        """每个测试方法前的设置"""
        test_name = method.__name__
        logger.info(f"开始测试: {test_name}")

        # 创建浏览器管理器
        self.browser_manager = SyncBrowserManager()
        self.browser_manager.start()

        # 创建浏览器上下文和页面
        self.page = self.browser_manager.new_page()

        # 创建工具实例
        self.finder = create_element_finder(self.page)
        self.actions = create_element_actions(self.page, self.finder)

        # 导航到首页
        self._navigate_to_home()

        # 记录开始时间
        self.start_time = time.time()

    def teardown_method(self, method):
        """每个测试方法后的清理"""
        test_name = method.__name__
        elapsed = time.time() - self.start_time

        # 截图（如果配置启用）
        if test_config.SCREENSHOT.get("on_success", True):
            self._take_screenshot(test_name)

        # 关闭浏览器
        self.browser_manager.stop()

        logger.info(f"测试完成: {test_name}，耗时: {elapsed:.2f}秒")

    def _navigate_to_home(self):
        """导航到首页"""
        try:
            self.page.goto(settings.front_end_url)
            self.page.wait_for_load_state("networkidle")
            logger.info(f"已导航到首页: {settings.front_end_url}")
        except Exception as e:
            logger.error(f"导航到首页失败: {e}")

    def _take_screenshot(self, test_name: str):
        """截图"""
        try:
            screenshot_dir = settings.SCREENSHOTS_DIR
            screenshot_dir.mkdir(parents=True, exist_ok=True)

            timestamp = time.strftime("%Y%m%d_%H%M%S")
            filename = f"{test_name}_{timestamp}.png"
            screenshot_path = screenshot_dir / filename

            self.page.screenshot(path=str(screenshot_path), full_page=True)
            logger.info(f"截图已保存: {screenshot_path}")
        except Exception as e:
            logger.error(f"截图失败: {e}")

    def login(self, username: str = None, password: str = None):
        """登录系统"""
        from tests.pages.login_page import LoginPage

        login_page = LoginPage(self.page, self.finder)
        return login_page.login(username, password)

    def navigate_to(self, menu_path: tuple):
        """导航到指定菜单页面"""
        success = self.finder.navigate_to(menu_path)
        if success:
            logger.info(f"已导航到: {' > '.join(menu_path)}")
        else:
            logger.error(f"导航失败: {' > '.join(menu_path)}")
        return success

    def create_crud_tester(self, tester_class=None) -> BaseCRUDTester:
        """创建CRUD测试器"""
        from utils.crud.base_tester import create_crud_tester

        if tester_class is None:
            from utils.crud.smart_crud_tester import SmartCRUDTester
            tester_class = SmartCRUDTester

        return create_crud_tester(self.page, self.finder, tester_class)

    def wait_for_loading(self, timeout: int = None):
        """等待加载完成"""
        timeout = timeout or test_config.TEST_CONFIG.get("wait_timeout", 5000)

        try:
            # 等待加载指示器消失
            self.page.wait_for_selector(".el-loading-mask, .vxe-loading",
                                        state="hidden", timeout=timeout)
        except:
            pass

        # 额外等待
        self.page.wait_for_timeout(500)

    def assert_element_visible(self, selector: str, message: str = None):
        """断言元素可见"""
        is_visible = self.finder.exists(selector)
        if not is_visible:
            error_msg = message or f"元素 {selector} 不可见"
            pytest.fail(error_msg)

    def assert_element_text(self, selector: str, expected_text: str,
                            message: str = None):
        """断言元素文本"""
        actual_text = self.finder.get_text(selector)
        if actual_text != expected_text:
            error_msg = message or f"元素 {selector} 文本不匹配: 期望 '{expected_text}', 实际 '{actual_text}'"
            pytest.fail(error_msg)

    def assert_element_contains_text(self, selector: str, expected_text: str,
                                     message: str = None):
        """断言元素包含文本"""
        actual_text = self.finder.get_text(selector)
        if expected_text not in actual_text:
            error_msg = message or f"元素 {selector} 不包含文本 '{expected_text}', 实际 '{actual_text}'"
            pytest.fail(error_msg)


class CRUDTest(BaseTest):
    """CRUD测试基类 - 专门用于CRUD测试"""

    def setup_method(self, method):
        """每个测试方法前的设置"""
        super().setup_method(method)

        # CRUD测试的额外设置
        self.test_data = {}
        self.test_results = []

        # 登录系统（如果需要）
        if hasattr(self, 'LOGIN_REQUIRED') and self.LOGIN_REQUIRED:
            self.login()

    def create_test_data(self, data_type: str = "default") -> Dict[str, Any]:
        """创建测试数据"""
        from utils.crud.data_generator import data_generator

        if data_type == "user":
            return data_generator.generate_user_data()
        elif data_type == "product":
            return data_generator.generate_product_data()
        elif data_type == "order":
            return data_generator.generate_order_data()
        else:
            # 默认测试数据
            return {
                "name": f"测试数据_{int(time.time())}",
                "code": f"TEST_{int(time.time())}",
                "description": "自动化测试创建的数据",
                "status": "active",
            }

    @screenshot_on_failure
    def test_create_operation(self, menu_path: tuple, test_data: Dict = None):
        """测试创建操作"""
        # 导航到页面
        self.navigate_to(menu_path)

        # 创建测试器
        from utils.crud.create_tester import create_create_tester
        tester = create_create_tester(self.page, self.finder)

        # 执行创建测试
        result = tester.test_create()

        # 记录结果
        self.test_results.append({
            "operation": "create",
            "result": result,
            "timestamp": time.time(),
        })

        # 断言
        assert result[0] == "success", f"创建操作失败: {result[1]}"

        return result

    @screenshot_on_failure
    def test_read_operation(self, menu_path: tuple, search_conditions: Dict = None):
        """测试读取操作"""
        # 导航到页面
        self.navigate_to(menu_path)

        # 创建测试器
        from utils.crud.read_tester import create_read_tester
        tester = create_read_tester(self.page, self.finder)

        # 执行读取测试
        result = tester.test_read(search_conditions)

        # 记录结果
        self.test_results.append({
            "operation": "read",
            "result": result,
            "timestamp": time.time(),
        })

        # 断言
        assert result[0] in ["success", "skip"], f"读取操作失败: {result[1]}"

        return result

    @screenshot_on_failure
    def test_update_operation(self, menu_path: tuple, row_index: int = 0,
                              update_fields: Dict = None):
        """测试更新操作"""
        # 导航到页面
        self.navigate_to(menu_path)

        # 创建测试器
        from utils.crud.update_tester import create_update_tester
        tester = create_update_tester(self.page, self.finder)

        # 执行更新测试
        result = tester.test_update(row_index, update_fields)

        # 记录结果
        self.test_results.append({
            "operation": "update",
            "result": result,
            "timestamp": time.time(),
        })

        # 断言
        assert result[0] == "success", f"更新操作失败: {result[1]}"

        return result

    @screenshot_on_failure
    def test_delete_operation(self, menu_path: tuple, row_index: int = 0):
        """测试删除操作"""
        # 导航到页面
        self.navigate_to(menu_path)

        # 创建测试器
        from utils.crud.delete_tester import create_delete_tester
        tester = create_delete_tester(self.page, self.finder)

        # 执行删除测试
        result = tester.test_delete(row_index)

        # 记录结果
        self.test_results.append({
            "operation": "delete",
            "result": result,
            "timestamp": time.time(),
        })

        # 断言
        assert result[0] == "success", f"删除操作失败: {result[1]}"

        return result


class APITest:
    """API测试基类"""

    def setup_method(self, method):
        """每个测试方法前的设置"""
        test_name = method.__name__
        logger.info(f"开始API测试: {test_name}")

        # 创建API客户端
        from utils.api.api_client import APIClient
        self.api_client = APIClient(base_url=settings.api_url)

        # 记录开始时间
        self.start_time = time.time()

    def teardown_method(self, method):
        """每个测试方法后的清理"""
        test_name = method.__name__
        elapsed = time.time() - self.start_time
        logger.info(f"API测试完成: {test_name}，耗时: {elapsed:.2f}秒")

    def assert_status_code(self, response, expected_code: int):
        """断言状态码"""
        actual_code = response.status_code
        assert actual_code == expected_code, \
            f"状态码不匹配: 期望 {expected_code}, 实际 {actual_code}, 响应: {response.text}"

    def assert_response_json(self, response, expected_keys: list):
        """断言响应JSON包含指定键"""
        json_data = response.json()
        missing_keys = [key for key in expected_keys if key not in json_data]
        assert not missing_keys, f"响应缺少键: {missing_keys}, 响应: {json_data}"

    def assert_response_contains(self, response, expected_text: str):
        """断言响应包含文本"""
        assert expected_text in response.text, \
            f"响应不包含文本 '{expected_text}', 响应: {response.text}"