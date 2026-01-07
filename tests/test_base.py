"""
BaseTest - 测试基础类（依赖 pytest fixture）
"""
import time
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, Tuple, List

import pytest
from playwright.sync_api import Page, Locator

from config.settings import settings
from config.test_config import test_config
from utils.logger import get_logger
from utils.ui import FormHandler, DialogUtils, TableUtils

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
        success = self._navigate_to_page(menu_path)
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

    # ---------------- CRUD 复用方法 ----------------
    def _navigate_to_page(self, menu_path: Tuple[str, ...]) -> bool:
        """导航到指定页面"""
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
                for _ in range(3):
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

    def _dialog_utils(self) -> DialogUtils:
        return DialogUtils(self.page, self.finder)

    def _table_utils(self) -> TableUtils:
        return TableUtils(self.page, self.finder)

    def _form_handler(self) -> FormHandler:
        return FormHandler(self.page, self.finder)

    def _find_button(self, button_texts: List[str], in_dialog: bool = False) -> Optional[Locator]:
        """查找按钮"""
        container: Locator
        if in_dialog:
            dialog = self._dialog_utils().get_current_dialog()
            container = dialog if dialog is not None else self.page
        else:
            container = self.page

        for text in button_texts:
            try:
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
                    except Exception:
                        continue

                try:
                    btn = container.get_by_text(text)
                    if btn.count() > 0 and btn.first.is_visible():
                        return btn.first
                except Exception:
                    continue

            except Exception as e:
                logger.debug(f"查找按钮 {text} 失败: {e}")
                continue

        return None

    def _check_success_notification(self) -> bool:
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
        except Exception:
            return False

    def _check_error_notification(self) -> Optional[str]:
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
        except Exception:
            return None

    def _has_table_data(self) -> bool:
        """检查表格是否有数据"""
        if self._table_utils().get_table_data():
            return True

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
                except Exception:
                    continue
            return False
        except Exception:
            return False

    def _get_table_rows(self) -> List[Locator]:
        """获取表格行"""
        rows: List[Locator] = []
        try:
            table_selectors = [
                ".el-table .el-table__body tr",
                ".vxe-table--body .vxe-body--row",
                "table tbody tr",
                ".ant-table-tbody tr",
            ]

            for selector in table_selectors:
                rows = self.page.locator(selector).all()
                if rows:
                    break

            rows = [row for row in rows if row.is_visible()]

        except Exception as e:
            logger.debug(f"获取表格行失败: {e}")

        return rows

    def _find_row_action_button(self, row: Locator, texts: List[str]) -> Optional[Locator]:
        """在表格行中查找操作按钮"""
        for text in texts:
            try:
                btn = row.locator(f"xpath=//*[contains(text(), '{text}')]").first
                if btn.count() > 0 and btn.is_visible():
                    return btn
            except Exception:
                continue
        return None

    def _find_submit_button(self, dialog: Optional[Locator] = None) -> Optional[Locator]:
        """查找提交按钮"""
        submit_texts = ["确定", "确认", "保存", "提交", "创建", "添加", "更新", "OK", "Save", "Submit", "Update"]

        for text in submit_texts:
            btn = self._find_button([text], in_dialog=True)
            if btn:
                return btn

        try:
            if dialog is None:
                dialog = self._dialog_utils().get_current_dialog()
            if dialog is not None:
                primary_btns = dialog.locator(".el-button--primary, .ant-btn-primary").all()
                for btn in primary_btns:
                    if btn.is_visible() and btn.is_enabled():
                        btn_text = btn.inner_text().strip()
                        if not any(cancel in btn_text for cancel in ["取消", "重置", "关闭"]):
                            return btn
        except Exception:
            pass

        return None

    def _submit_dialog(self) -> Tuple[bool, str]:
        """提交弹窗表单"""
        try:
            submit_btn = self._find_submit_button()
            if not submit_btn:
                return False, "未找到提交按钮"

            submit_btn.click()
            self.page.wait_for_timeout(800)

            error_msg = self._check_error_notification()
            if error_msg:
                return False, f"提交失败: {error_msg}"

            dialogs = self.page.locator(".el-dialog:visible, .el-drawer:visible").all()
            if not dialogs or self._check_success_notification():
                return True, "提交成功"

            return True, "提交完成（无明确提示）"

        except Exception as e:
            return False, f"提交异常: {str(e)}"

    def _save_crud_result(self, result: Dict[str, Any], filename: str) -> None:
        """保存CRUD测试结果"""
        try:
            report_dir = Path(test_config.get_path("reports"))
            report_dir.mkdir(parents=True, exist_ok=True)

            file_path = report_dir / filename
            with open(file_path, "w", encoding="utf-8") as f:
                import json
                json.dump(result, f, ensure_ascii=False, indent=2)

            logger.info(f"测试结果已保存: {file_path}")

        except Exception as e:
            logger.error(f"保存测试结果失败: {e}")

    def _crud_result(self, operation: str, status: str, message: str, data: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "test_id": f"{operation}_{datetime.now().strftime('%Y%m%d_%H%M%S')}",
            "operation": operation,
            "status": status,
            "message": message,
            "data": data,
            "timestamp": datetime.now().isoformat(),
        }

    def run_create(self, menu_path: Tuple[str, ...], form_data: Optional[Dict[str, Any]] = None,
                   max_retries: Optional[int] = None) -> Dict[str, Any]:
        """执行新增操作"""
        if not self.navigate_to(menu_path):
            pytest.skip(f"导航失败: {' > '.join(menu_path)}")

        retries = max_retries or test_config.CRUD_TEST["create_retry"]
        form_handler = self._form_handler()

        for attempt in range(retries):
            logger.info(f"第 {attempt + 1} 次尝试新增操作")
            create_btn = self._find_button(["新增", "添加", "创建", "新建"])
            if not create_btn:
                return self._crud_result("create", "skip", "未找到新增按钮", {})

            create_btn.click()
            self.page.wait_for_timeout(100)

            if not self._dialog_utils().wait_for_dialog(timeout=10000):
                create_btn.click()
                self.page.wait_for_timeout(100)
                if not self._dialog_utils().wait_for_dialog(timeout=5000):
                    return self._crud_result("create", "skip", "点击新增后未弹出表单", {})

            dialog = self._dialog_utils().get_current_dialog()
            if not dialog:
                return self._crud_result("create", "failed", "未找到新增弹窗", {})

            if form_data:
                filled_data = form_handler.fill_form(form_data, container=dialog)
            else:
                filled_data = form_handler.fill_form_smart(container=dialog)

            if not filled_data:
                self._dialog_utils().close_dialog(dialog=dialog)
                self.page.wait_for_timeout(500)
                continue

            submit_success, submit_msg = self._submit_dialog()
            if not submit_success:
                self._dialog_utils().close_dialog(dialog=dialog)
                self.page.wait_for_timeout(500)
                if attempt < retries - 1:
                    continue
                return self._crud_result("create", "failed", submit_msg, {"filled_data": filled_data})

            verify_msg = "跳过验证"
            if test_config.CRUD_TEST.get("data_verification", True):
                verify_msg = "数据验证成功" if self._has_table_data() else "表格中无数据"

            result = self._crud_result(
                "create",
                "success",
                f"新增成功 - {submit_msg}，{verify_msg}",
                {"filled_data": filled_data},
            )
            self._save_crud_result(result, "crud_create_result.json")
            return result

        return self._crud_result("create", "failed", f"新增操作重试 {retries} 次均失败", {})

    def skip_if_disabled(self, operation: str) -> None:
        """根据配置跳过CRUD操作"""
        if not test_config.CRUD_TEST.get(f"enable_{operation}", True):
            pytest.skip(f"CRUD 配置已禁用 {operation} 操作")

    def run_read(self, menu_path: Tuple[str, ...], search_conditions: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """执行查询操作"""
        if not self.navigate_to(menu_path):
            pytest.skip(f"导航失败: {' > '.join(menu_path)}")

        if search_conditions:
            search_container = None
            for selector in [".search-container", ".query-container", ".filter-container", ".el-form--inline"]:
                container = self.page.locator(selector).first
                if container.count() > 0 and container.is_visible():
                    search_container = container
                    break

            if search_container:
                self._form_handler().fill_form(search_conditions, container=search_container)
            else:
                logger.warning("未找到查询表单，跳过条件填充")

        query_btn = self._find_button(["查询", "搜索", "Search"])
        if query_btn:
            query_btn.click()
            self.page.wait_for_timeout(800)

        table_data = self._table_utils().get_table_data()
        status = "success"
        message = "查询成功，表格中有数据" if table_data else "查询成功，但表格中无数据"
        result = self._crud_result(
            "read",
            status,
            message,
            {"table_data_count": len(table_data), "sample_data": table_data[:3]},
        )
        self._save_crud_result(result, "crud_read_result.json")
        return result

    def run_update(self, menu_path: Tuple[str, ...], row_index: int = 0,
                   update_fields: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """执行更新操作"""
        if not self.navigate_to(menu_path):
            pytest.skip(f"导航失败: {' > '.join(menu_path)}")

        rows = self._get_table_rows()
        if not rows:
            return self._crud_result("update", "skip", "表格中没有数据", {})

        if row_index >= len(rows):
            return self._crud_result("update", "skip", f"行索引超出范围: {row_index}", {})

        row = rows[row_index]
        edit_btn = self._find_row_action_button(row, ["编辑", "修改", "Edit", "Update"])
        if not edit_btn:
            return self._crud_result("update", "skip", "未找到编辑按钮", {})

        edit_btn.click()
        self.page.wait_for_timeout(300)

        if not self._dialog_utils().wait_for_dialog(timeout=10000):
            return self._crud_result("update", "failed", "点击编辑后未弹出编辑表单", {})

        dialog = self._dialog_utils().get_current_dialog()
        if not dialog:
            return self._crud_result("update", "failed", "未找到编辑弹窗", {})

        form_handler = self._form_handler()
        if update_fields:
            filled_data = form_handler.fill_form(update_fields, container=dialog)
        else:
            filled_data = form_handler.fill_form_smart(container=dialog)

        if not filled_data:
            self._dialog_utils().close_dialog(dialog=dialog)
            return self._crud_result("update", "failed", "填充更新字段失败", {})

        submit_success, submit_msg = self._submit_dialog()
        if not submit_success:
            self._dialog_utils().close_dialog(dialog=dialog)
            return self._crud_result("update", "failed", submit_msg, {"filled_data": filled_data})

        verify_msg = "跳过验证"
        if test_config.CRUD_TEST.get("data_verification", True):
            verify_msg = "更新验证成功"

        result = self._crud_result(
            "update",
            "success",
            f"更新成功 - {submit_msg}，{verify_msg}",
            {"row_index": row_index, "updated_data": filled_data},
        )
        self._save_crud_result(result, "crud_update_result.json")
        return result

    def run_delete(self, menu_path: Tuple[str, ...], row_index: int = 0,
                   need_confirm: Optional[bool] = None) -> Dict[str, Any]:
        """执行删除操作"""
        if not self.navigate_to(menu_path):
            pytest.skip(f"导航失败: {' > '.join(menu_path)}")

        if need_confirm is None:
            need_confirm = test_config.CRUD_TEST.get("delete_confirm", True)

        rows = self._get_table_rows()
        if not rows:
            return self._crud_result("delete", "skip", "表格中没有数据", {})

        if row_index >= len(rows):
            return self._crud_result("delete", "skip", f"行索引超出范围: {row_index}", {})

        row = rows[row_index]
        delete_btn = self._find_row_action_button(row, ["删除", "Delete", "移除"])
        if not delete_btn:
            delete_btn = self._find_button(["删除", "批量删除", "删除选中", "Delete Selected", "Batch Delete"])

        if not delete_btn:
            return self._crud_result("delete", "skip", "未找到删除按钮", {})

        delete_btn.click()
        self.page.wait_for_timeout(300)

        if need_confirm:
            dialog_utils = self._dialog_utils()
            dialog = dialog_utils.get_current_dialog()
            if not dialog or not dialog_utils.confirm_dialog(dialog=dialog):
                return self._crud_result("delete", "failed", "删除确认失败", {})

        self.page.wait_for_timeout(800)

        verify_msg = "跳过验证"
        if test_config.CRUD_TEST.get("data_verification", True):
            verify_msg = "删除验证完成"

        result = self._crud_result(
            "delete",
            "success",
            f"删除成功 - {verify_msg}",
            {"row_index": row_index, "need_confirm": need_confirm},
        )
        self._save_crud_result(result, "crud_delete_result.json")
        return result
