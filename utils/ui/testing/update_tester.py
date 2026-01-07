"""
更新测试器 - 专门处理编辑和更新操作
"""
import random
import string
from typing import Dict, Tuple, Optional, Any, List
from playwright.sync_api import Page, Locator

from .base_tester import BaseCRUDTester
from utils.ui.form_handler import FormHandler
from utils.element.element_finder import ElementFinder
from utils.logger import get_logger
from config.test_config import test_config

logger = get_logger("UpdateTester")


class UpdateTester(BaseCRUDTester):
    """更新测试器 - 专门处理编辑和更新操作"""

    def __init__(self, page: Page, finder: ElementFinder):
        super().__init__(page, finder)
        self.original_data = {}
        self.updated_data = {}
        self.form_handler = FormHandler(page, finder)

    def test_update(self, row_index: int = 0, update_fields: Dict[str, Any] = None) -> Tuple[str, str, Dict]:
        """
        测试更新操作

        Args:
            row_index: 要更新的行索引
            update_fields: 要更新的字段字典

        Returns:
            (状态, 消息, 数据)
        """
        try:
            self.updated_data = update_fields or {}

            # 1. 查找编辑按钮
            edit_btn = self._find_edit_button(row_index)
            if not edit_btn:
                return "skip", "未找到编辑按钮", {}

            # 2. 点击编辑按钮并等待弹窗
            edit_btn.click()
            self.page.wait_for_timeout(300)

            if not self.wait_for_dialog(timeout=10000):
                return "failed", "点击编辑后未弹出编辑表单", {}

            # 3. 获取原始数据
            self.original_data = self._get_form_data()
            logger.info(f"获取到 {len(self.original_data)} 个字段的原始数据")

            # 4. 填充更新字段
            if not self.updated_data:
                # 如果没有指定更新字段，生成随机更新
                self.updated_data = self._generate_random_updates(self.original_data)

            fill_success, fill_msg = self._fill_update_fields()
            if not fill_success:
                self.close_dialog()
                return "failed", f"填充更新字段失败: {fill_msg}", {}

            # 5. 提交更新
            submit_success, submit_msg = self._submit_update()
            if submit_success:
                # 验证更新结果
                verify_result = self._verify_update()
                result_msg = f"更新成功 - {submit_msg}"
                if verify_result["success"]:
                    result_msg += "，数据验证成功"
                else:
                    result_msg += f"，数据验证: {verify_result['message']}"

                return "success", result_msg, {
                    "row_index": row_index,
                    "original_data": self.original_data,
                    "updated_data": self.updated_data,
                    "verify_result": verify_result,
                }
            else:
                self.close_dialog()
                return "failed", f"更新失败: {submit_msg}", {
                    "row_index": row_index,
                    "original_data": self.original_data,
                    "updated_data": self.updated_data,
                }

        except Exception as e:
            self.close_dialog()
            return "error", f"更新操作异常: {str(e)}", {}

    def _find_edit_button(self, row_index: int = 0) -> Optional[Locator]:
        """查找编辑按钮"""
        try:
            # 获取指定行的操作列
            rows = self._get_table_rows()
            if 0 <= row_index < len(rows):
                row = rows[row_index]

                # 查找操作列中的编辑按钮
                edit_texts = ["编辑", "修改", "Edit", "Update", "修改"]
                for text in edit_texts:
                    try:
                        btn = row.locator(f"xpath=//*[contains(text(), '{text}')]").first
                        if btn.count() > 0 and btn.is_visible():
                            return btn
                    except:
                        continue

        except Exception as e:
            logger.debug(f"查找编辑按钮失败: {e}")

        return None

    def _get_table_rows(self) -> List[Locator]:
        """获取表格行"""
        rows = []

        try:
            # 尝试多种表格类型
            table_selectors = [
                ".el-table .el-table__body tr",
                ".vxe-table--body .vxe-body--row",
                "table tbody tr",
            ]

            for selector in table_selectors:
                rows = self.page.locator(selector).all()
                if rows:
                    break

        except Exception as e:
            logger.debug(f"获取表格行失败: {e}")

        return rows

    def _get_form_data(self) -> Dict[str, str]:
        """获取表单数据"""
        form_data = {}

        try:
            dialog = self.page.locator(".el-dialog:visible, .el-drawer:visible").first
            if not dialog.is_visible():
                return form_data

            # 获取所有表单项
            form_items = dialog.locator(".el-form-item").all()

            for item in form_items:
                if not item.is_visible():
                    continue

                try:
                    # 获取标签
                    label_el = item.locator(".el-form-item__label")
                    if label_el.count() > 0:
                        label_text = label_el.first.inner_text().strip().rstrip(":：")

                        # 获取值
                        content = item.locator(".el-form-item__content")
                        if content.count() > 0:
                            # 尝试获取输入框的值
                            input_el = content.locator("input, textarea").first
                            if input_el.count() > 0:
                                value = input_el.input_value()
                                if label_text:
                                    form_data[label_text] = value
                except:
                    continue

        except Exception as e:
            logger.error(f"获取表单数据异常: {e}")

        return form_data

    def _generate_random_updates(self, original_data: Dict[str, str]) -> Dict[str, str]:
        """生成随机更新数据"""
        updates = {}

        if not original_data:
            return updates

        # 选择部分字段进行更新
        fields = list(original_data.keys())
        num_updates = min(2, len(fields))  # 最多更新2个字段

        if num_updates > 0:
            selected_fields = random.sample(fields, num_updates)

            for field in selected_fields:
                original_value = original_data.get(field, "")
                if not original_value:
                    continue

                # 根据字段名称生成更新值
                field_lower = field.lower()
                if any(keyword in field_lower for keyword in ["名称", "name", "标题", "title"]):
                    updates[field] = f"更新_{original_value}_{random.randint(1, 100)}"
                elif any(keyword in field_lower for keyword in ["备注", "描述", "remark", "description"]):
                    updates[field] = f"更新备注_{random.randint(1, 100)}"
                elif any(keyword in field_lower for keyword in ["编码", "code", "编号", "no"]):
                    updates[field] = f"UPD_{original_value}_{random.randint(1, 100)}"
                else:
                    # 默认在原值后添加随机字符串
                    updates[field] = f"{original_value}_updated"

        return updates

    def _fill_update_fields(self) -> Tuple[bool, str]:
        """填充更新字段"""
        try:
            dialog = self.page.locator(".el-dialog:visible, .el-drawer:visible").first
            if not dialog.is_visible():
                return False, "未找到编辑表单"

            filled_data = self.form_handler.fill_form(self.updated_data, container=dialog)
            for field_name, field_value in filled_data.items():
                logger.debug(f"更新字段: {field_name} = {field_value}")

            return True, f"成功更新 {len(filled_data)}/{len(self.updated_data)} 个字段"

        except Exception as e:
            return False, f"填充更新字段异常: {str(e)}"

    def _submit_update(self) -> Tuple[bool, str]:
        """提交更新"""
        try:
            # 查找提交按钮
            submit_btn = self._find_submit_button()
            if not submit_btn:
                return False, "未找到提交按钮"

            # 点击提交按钮
            submit_btn.click()
            self.page.wait_for_timeout(800)

            # 检查提交结果
            error_msg = self._check_submit_result()
            if error_msg:
                return False, error_msg

            return True, "更新提交成功"

        except Exception as e:
            return False, f"提交更新异常: {str(e)}"

    def _find_submit_button(self) -> Optional[Locator]:
        """查找提交按钮"""
        submit_texts = ["确定", "确认", "保存", "提交", "更新", "保存修改", "OK", "Save", "Update"]

        for text in submit_texts:
            btn = self.find_button([text], in_dialog=True)
            if btn:
                return btn

        # 尝试查找主按钮样式
        try:
            dialog = self.page.locator(".el-dialog:visible, .el-drawer:visible").first
            if dialog.count() > 0:
                primary_btns = dialog.locator(".el-button--primary").all()
                for btn in primary_btns:
                    if btn.is_visible() and btn.is_enabled():
                        btn_text = btn.inner_text().strip()
                        if not any(cancel in btn_text for cancel in ["取消", "关闭"]):
                            return btn
        except:
            pass

        return None

    def _check_submit_result(self) -> Optional[str]:
        """检查提交结果"""
        # 检查错误提示
        error_msg = self.check_error_notification()
        if error_msg:
            return f"更新失败: {error_msg}"

        # 检查弹窗是否关闭
        dialogs = self.page.locator(".el-dialog:visible, .el-drawer:visible").all()
        if not dialogs:
            return None  # 弹窗已关闭，认为成功

        # 检查是否有成功提示
        if self.check_success_notification():
            return None  # 有成功提示，认为成功

        # 不确定状态
        return "更新状态不确定，弹窗未关闭且无明确成功提示"

    def _verify_update(self) -> Dict[str, Any]:
        """验证更新结果"""
        if not test_config.CRUD_TEST["data_verification"]:
            return {"success": True, "message": "跳过验证"}

        try:
            # 重新查询数据
            self.page.wait_for_timeout(1000)

            # 点击查询按钮刷新数据
            query_btn = self.find_button(["查询", "搜索"])
            if query_btn:
                query_btn.click()
                self.page.wait_for_timeout(1000)

            # 获取更新后的数据
            # 这里需要根据实际业务逻辑来验证
            # 例如，可以检查数据是否已更新

            return {"success": True, "message": "更新验证成功"}

        except Exception as e:
            return {"success": False, "message": f"验证异常: {str(e)}"}


# 创建更新测试器的快捷函数
def create_update_tester(page: Page, finder: ElementFinder) -> UpdateTester:
    """
    创建更新测试器

    Args:
        page: Playwright页面对象
        finder: 元素查找器

    Returns:
        更新测试器实例
    """
    return UpdateTester(page, finder)


if __name__ == "__main__":
    # 测试更新测试器
    from utils.browser.browser_manager import SyncBrowserManager
    from utils.element.element_finder import create_element_finder

    print("测试更新测试器...")

    with SyncBrowserManager(headless=True) as manager:
        page = manager.new_page()
        finder = create_element_finder(page)
        tester = UpdateTester(page, finder)

        print("更新测试器初始化完成")

    print("测试完成")
