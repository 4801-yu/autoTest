"""
CRUD基础测试器 - 提供通用的CRUD测试功能
"""
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Dict, Tuple, Optional, Any
from datetime import datetime

from playwright.sync_api import Page

from utils.element.element_finder import ElementFinder
from utils.logger import get_logger
from config.test_config import test_config
from config.settings import settings

logger = get_logger("BaseTester")


class BaseCRUDTester(ABC):
    """CRUD基础测试器抽象类"""

    def __init__(self, page: Page, finder: ElementFinder):
        """
        初始化基础测试器

        Args:
            page: Playwright页面对象
            finder: 元素查找器
        """
        self.page = page
        self.finder = finder
        self.test_data = {}
        self.test_results = []

    @abstractmethod
    def test_create(self) -> Tuple[str, str, Dict]:
        """测试新增操作"""
        pass

    @abstractmethod
    def test_read(self) -> Tuple[str, str, Dict]:
        """测试查询操作"""
        pass

    @abstractmethod
    def test_update(self) -> Tuple[str, str, Dict]:
        """测试更新操作"""
        pass

    @abstractmethod
    def test_delete(self) -> Tuple[str, str, Dict]:
        """测试删除操作"""
        pass

    # ================= 通用方法 =================

    def execute_test(self, operation: str, **kwargs) -> Dict[str, Any]:
        """
        执行测试操作

        Args:
            operation: 操作类型
            **kwargs: 测试参数

        Returns:
            测试结果
        """
        start_time = datetime.now()
        test_id = f"{operation}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"

        logger.info(f"开始执行 {operation} 测试")

        try:
            if operation == "create":
                status, message, data = self.test_create(**kwargs)
            elif operation == "read":
                status, message, data = self.test_read(**kwargs)
            elif operation == "update":
                status, message, data = self.test_update(**kwargs)
            elif operation == "delete":
                status, message, data = self.test_delete(**kwargs)
            else:
                raise ValueError(f"不支持的操作类型: {operation}")

            elapsed = (datetime.now() - start_time).total_seconds()

            result = {
                "test_id": test_id,
                "operation": operation,
                "status": status,
                "message": message,
                "data": data,
                "elapsed_seconds": elapsed,
                "timestamp": datetime.now().isoformat(),
            }

            self.test_results.append(result)

            logger.info(f"{operation} 测试完成: {status} ({elapsed:.2f}秒)")
            return result

        except Exception as e:
            elapsed = (datetime.now() - start_time).total_seconds()
            error_result = {
                "test_id": test_id,
                "operation": operation,
                "status": "error",
                "message": f"测试执行异常: {str(e)}",
                "data": {},
                "elapsed_seconds": elapsed,
                "timestamp": datetime.now().isoformat(),
            }

            self.test_results.append(error_result)
            logger.error(f"{operation} 测试异常: {e}")
            return error_result

    def run_all_tests(self) -> Dict[str, Any]:
        """
        运行所有CRUD测试

        Returns:
            测试汇总结果
        """
        logger.info("开始运行所有CRUD测试")

        results = {}
        operations = []

        if test_config.CRUD_TEST["enable_create"]:
            operations.append("create")
        if test_config.CRUD_TEST["enable_read"]:
            operations.append("read")
        if test_config.CRUD_TEST["enable_update"]:
            operations.append("update")
        if test_config.CRUD_TEST["enable_delete"]:
            operations.append("delete")

        for operation in operations:
            result = self.execute_test(operation)
            results[operation] = result

        summary = self._generate_summary(results)

        logger.info("所有CRUD测试完成")
        return {
            "summary": summary,
            "details": results,
            "test_results": self.test_results,
        }

    def _generate_summary(self, results: Dict[str, Any]) -> Dict[str, Any]:
        """生成测试汇总"""
        summary = {
            "total_tests": len(results),
            "passed": 0,
            "failed": 0,
            "skipped": 0,
            "errors": 0,
            "total_time": 0,
            "operations": {},
        }

        for op, result in results.items():
            status = result["status"]
            summary["total_time"] += result["elapsed_seconds"]

            if status == "success":
                summary["passed"] += 1
            elif status == "failed":
                summary["failed"] += 1
            elif status == "skip":
                summary["skipped"] += 1
            elif status == "error":
                summary["errors"] += 1

            summary["operations"][op] = {
                "status": status,
                "message": result["message"],
                "elapsed": result["elapsed_seconds"],
            }

        return summary

    # ================= 页面导航 =================

    def navigate_to_page(self, menu_path: Tuple[str, ...]) -> bool:
        """
        导航到指定页面

        Args:
            menu_path: 菜单路径元组

        Returns:
            是否导航成功
        """
        try:
            logger.info(f"导航到页面: {' > '.join(menu_path)}")

            # 回到首页
            self.page.goto(f"{settings.front_end_url}/home")
            self.page.wait_for_timeout(2000)

            # 等待菜单加载
            self.page.wait_for_selector(".el-menu", timeout=10000)
            self.page.wait_for_timeout(500)

            # 按层级点击菜单
            for level, item in enumerate(menu_path):
                if not item:
                    continue

                clicked = False
                for retry in range(3):
                    try:
                        menu_items = self.page.get_by_text(item, exact=True).all()
                        visible_items = [el for el in menu_items if el.is_visible()]

                        if visible_items:
                            if len(visible_items) > 1 and level > 0:
                                visible_items[-1].click()
                            else:
                                visible_items[0].click()
                            clicked = True
                            break
                    except Exception as e:
                        logger.debug(f"点击菜单项失败: {e}")

                    self.page.wait_for_timeout(500)

                if not clicked:
                    logger.warning(f"无法点击菜单项: {item}")
                    return False

                self.page.wait_for_timeout(300)

            # 等待页面加载完成
            self.page.wait_for_timeout(1000)
            self.page.wait_for_selector("button, .vxe-table, .el-table", timeout=10000)

            logger.info("页面导航成功")
            return True

        except Exception as e:
            logger.error(f"页面导航失败: {e}")
            return False

    # ================= 按钮查找 =================

    def find_button(self, button_texts: list, in_dialog: bool = False) -> Optional[Any]:
        """
        查找按钮

        Args:
            button_texts: 按钮文本列表
            in_dialog: 是否在弹窗中查找

        Returns:
            找到的按钮元素或None
        """
        container = self._get_current_container(in_dialog)

        for text in button_texts:
            try:
                # 多种查找策略
                xpaths = [
                    f"//button[.//span[normalize-space()='{text}']]",
                    f"//button[normalize-space()='{text}']",
                    f"//a[.//span[normalize-space()='{text}']]",
                ]

                for xpath in xpaths:
                    try:
                        btn = container.locator(f"xpath={xpath}").first
                        if btn.is_visible() and btn.is_enabled():
                            return btn
                    except:
                        continue

                # 使用get_by_text
                try:
                    btn = container.get_by_text(text)
                    if btn.count() > 0 and btn.first.is_visible():
                        return btn.first
                except:
                    continue

            except Exception as e:
                logger.debug(f"查找按钮 {text} 失败: {e}")
                continue

        return None

    def _get_current_container(self, in_dialog: bool):
        """获取当前容器"""
        if in_dialog:
            dialogs = self.page.locator(".el-dialog:visible, .el-drawer:visible").all()
            if dialogs:
                return dialogs[-1]
        return self.page

    # ================= 弹窗处理 =================

    def wait_for_dialog(self, timeout: int = 5000) -> bool:
        """等待弹窗出现"""
        try:
            self.page.wait_for_selector(
                ".el-dialog:visible, .el-drawer:visible",
                state="visible",
                timeout=timeout
            )
            return True
        except:
            return False

    def close_dialog(self):
        """关闭弹窗"""
        try:
            # 尝试点击关闭按钮
            close_selectors = [
                "//div[contains(@class,'el-dialog')]//button[contains(@class,'el-dialog__headerbtn')]",
                "//div[contains(@class,'el-drawer')]//button[contains(@class,'el-drawer__close-btn')]",
                "//button[.//span[text()='取消']]",
            ]

            for selector in close_selectors:
                try:
                    close_btn = self.page.locator(f"xpath={selector}").first
                    if close_btn.is_visible():
                        close_btn.click()
                        self.page.wait_for_timeout(50)
                        return
                except:
                    continue

            # 按ESC键
            self.page.keyboard.press("Escape")
            self.page.wait_for_timeout(50)

        except:
            pass

    # ================= 数据验证 =================

    def check_success_notification(self) -> bool:
        """检查成功提示"""
        try:
            success_selectors = [
                ".el-notification--success",
                ".el-message--success",
            ]

            for selector in success_selectors:
                if self.page.locator(selector).count() > 0:
                    return True
            return False
        except:
            return False

    def check_error_notification(self) -> Optional[str]:
        """检查错误提示"""
        try:
            error_selectors = [
                ".el-notification--error",
                ".el-message--error",
                ".el-form-item__error",
            ]

            for selector in error_selectors:
                elements = self.page.locator(selector).all()
                for element in elements:
                    if element.is_visible():
                        text = element.inner_text().strip()
                        if text:
                            return text
            return None
        except:
            return None

    def has_table_data(self) -> bool:
        """检查表格是否有数据"""
        try:
            row_selectors = [
                "//div[contains(@class,'vxe-table--body-wrapper')]//tr[contains(@class,'vxe-body--row')]",
                "//tbody//tr[td]",
                "//div[contains(@class,'el-table__body')]//tr",
            ]

            for selector in row_selectors:
                try:
                    rows = self.page.locator(f"xpath={selector}").all()
                    visible_rows = [r for r in rows if r.is_visible()]
                    if len(visible_rows) > 0:
                        return True
                except:
                    continue
            return False
        except:
            return False

    # ================= 工具方法 =================

    def save_test_result(self, result: Dict[str, Any],
                        filename: str = "crud_test_result.json"):
        """保存测试结果"""
        import json
        from pathlib import Path

        try:
            report_dir = Path(test_config.get_path("reports"))
            report_dir.mkdir(parents=True, exist_ok=True)

            file_path = report_dir / filename
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(result, f, ensure_ascii=False, indent=2)

            logger.info(f"测试结果已保存: {file_path}")

        except Exception as e:
            logger.error(f"保存测试结果失败: {e}")

    def take_screenshot(self, name: str = None, full_page: bool = False):
        """截图"""
        if not test_config.SCREENSHOT["on_success"] and not test_config.SCREENSHOT["on_failure"]:
            return

        try:
            screenshot_dir = Path(test_config.get_path("screenshots"))
            screenshot_dir.mkdir(parents=True, exist_ok=True)

            if name is None:
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                name = f"screenshot_{timestamp}.png"

            screenshot_path = screenshot_dir / name
            self.page.screenshot(path=str(screenshot_path), full_page=full_page)

            logger.info(f"截图已保存: {screenshot_path}")

        except Exception as e:
            logger.error(f"截图失败: {e}")


class SmartCRUDTester(BaseCRUDTester):
    """智能CRUD测试器 - 实现基础功能"""

    def test_create(self) -> Tuple[str, str, Dict]:
        """测试新增操作（基础实现）"""
        logger.warning("test_create 方法需要子类实现")
        return "skip", "需要子类实现", {}

    def test_read(self) -> Tuple[str, str, Dict]:
        """测试查询操作（基础实现）"""
        try:
            # 查找查询按钮
            query_btn = self.find_button(["查询", "搜索", "Search"])
            if not query_btn:
                return "skip", "未找到查询按钮", {}

            # 点击查询
            query_btn.click()
            self.page.wait_for_timeout(800)

            # 检查表格数据
            if self.has_table_data():
                return "success", "查询成功，表格中有数据", {}
            else:
                return "success", "查询成功，但表格中无数据", {}

        except Exception as e:
            return "error", f"查询操作异常: {str(e)}", {}

    def test_update(self) -> Tuple[str, str, Dict]:
        """测试更新操作（基础实现）"""
        logger.warning("test_update 方法需要子类实现")
        return "skip", "需要子类实现", {}

    def test_delete(self) -> Tuple[str, str, Dict]:
        """测试删除操作（基础实现）"""
        logger.warning("test_delete 方法需要子类实现")
        return "skip", "需要子类实现", {}


# 创建测试器的快捷函数
def create_crud_tester(page: Page, finder: ElementFinder,
                      tester_class: type = SmartCRUDTester) -> BaseCRUDTester:
    """
    创建CRUD测试器

    Args:
        page: Playwright页面对象
        finder: 元素查找器
        tester_class: 测试器类

    Returns:
        CRUD测试器实例
    """
    return tester_class(page, finder)


if __name__ == "__main__":
    # 测试基础测试器
    from utils.browser.browser_manager import SyncBrowserManager

    print("测试基础CRUD测试器...")
    with SyncBrowserManager(headless=True) as manager:
        page = manager.new_page()
        from utils.element.element_finder import create_element_finder
        finder = create_element_finder(page)

        tester = SmartCRUDTester(page, finder)

        # 测试查询功能
        page.goto("https://www.baidu.com")
        result = tester.test_read()
        print(f"查询测试结果: {result}")

        print("测试完成")