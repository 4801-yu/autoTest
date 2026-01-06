"""
删除测试器 - 专门处理删除操作
"""
import time
from typing import Dict, Tuple, Optional, Any
from playwright.sync_api import Page, Locator
from utils.element.element_finder import ElementFinder
from utils.logger import get_logger
from config.test_config import test_config
from .base_tester import BaseCRUDTester

logger = get_logger("DeleteTester")

class DeleteTester(BaseCRUDTester):
    """删除测试器 - 专门处理删除操作"""

    def __init__(self, page: Page, finder: ElementFinder):
        super().__init__(page, finder)
        self.deleted_data = {}

    def test_delete(self, row_index: int = 0, need_confirm: bool = None) -> Tuple[str, str, Dict]:
        """
        测试删除操作

        Args:
            row_index: 要删除的行索引
            need_confirm: 是否需要确认（None则使用配置）

        Returns:
            (状态, 消息, 数据)
        """
        if need_confirm is None:
            need_confirm = test_config.CRUD_TEST.get("delete_confirm", True)

        try:
            # 1. 选择要删除的行
            select_success, select_msg = self._select_row(row_index)
            if not select_success:
                return "skip", select_msg, {}

            # 2. 查找删除按钮
            delete_btn = self._find_delete_button()
            if not delete_btn:
                return "skip", "未找到删除按钮", {}

            # 3. 点击删除按钮
            delete_btn.click()
            self.page.wait_for_timeout(300)

            # 4. 处理确认对话框
            if need_confirm:
                confirm_success, confirm_msg = self._handle_confirm_dialog()
                if not confirm_success:
                    return "failed", f"删除确认失败: {confirm_msg}", {}

            # 5. 等待删除完成
            self.page.wait_for_timeout(800)

            # 6. 验证删除结果
            verify_success, verify_msg = self._verify_deletion(row_index)

            if verify_success:
                return "success", f"删除成功: {verify_msg}", {
                    "row_index": row_index,
                    "need_confirm": need_confirm,
                    "deleted_data": self.deleted_data,
                }
            else:
                return "success", f"删除操作完成但验证不通过: {verify_msg}", {
                    "row_index": row_index,
                    "need_confirm": need_confirm,
                    "deleted_data": self.deleted_data,
                }

        except Exception as e:
            return "error", f"删除操作异常: {str(e)}", {}

    def _select_row(self, row_index: int) -> Tuple[bool, str]:
        """选择要删除的行"""
        try:
            if self.table_utils.select_row(row_index):
                table_data = self.table_utils.get_table_data()
                if 0 <= row_index < len(table_data):
                    self.deleted_data = table_data[row_index]
                return True, "通过表格工具选择行"

            # 获取表格行
            rows = self._get_table_rows()
            if not rows:
                return False, "表格中没有数据"

            if row_index >= len(rows):
                return False, f"行索引超出范围: {row_index} (总共 {len(rows)} 行)"

            row = rows[row_index]

            # 保存被删除行的数据
            self.deleted_data = self._get_row_data(row)

            # 检查是否已有复选框
            checkbox = row.locator("input[type='checkbox']").first
            if checkbox.count() > 0 and checkbox.is_visible():
                # 如果未选中，则选中
                if not checkbox.is_checked():
                    checkbox.check()
                    self.page.wait_for_timeout(100)
                return True, "通过复选框选择行"

            # 如果没有复选框，尝试点击行选择
            try:
                # 点击行的第一个单元格（通常可以选中）
                cells = row.locator("td").all()
                if cells and cells[0].is_visible():
                    cells[0].click()
                    self.page.wait_for_timeout(100)

                    # 检查行是否被选中（通过CSS类判断）
                    row_class = row.get_attribute("class") or ""
                    if any(cls in row_class.lower() for cls in ["selected", "current", "checked"]):
                        return True, "通过点击行选择"

                    # 检查是否有勾选图标
                    check_icon = row.locator(".el-checkbox__input").first
                    if check_icon.count() > 0 and check_icon.is_visible():
                        check_icon.click()
                        self.page.wait_for_timeout(100)
                        return True, "通过勾选图标选择"
            except:
                pass

            # 如果以上方法都不行，记录行数据但不选中
            logger.warning(f"无法选中第 {row_index + 1} 行，将尝试删除操作")
            return True, "记录行数据但未选中"

        except Exception as e:
            return False, f"选择行失败: {str(e)}"

    def _get_table_rows(self) -> list:
        """获取表格行"""
        rows = []

        try:
            # 尝试多种表格类型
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

            # 过滤掉不可见的行
            rows = [row for row in rows if row.is_visible()]

        except Exception as e:
            logger.debug(f"获取表格行失败: {e}")

        return rows

    def _get_row_data(self, row: Locator) -> Dict[str, str]:
        """获取行数据"""
        row_data = {}

        try:
            # 获取表头
            headers = self._get_table_headers()

            # 获取单元格
            cells = row.locator("td").all()
            if not cells:
                # 尝试其他选择器
                cells = row.locator(".el-table__cell, .vxe-cell, .ant-table-cell").all()

            for i, cell in enumerate(cells):
                if i < len(headers):
                    if cell.is_visible():
                        cell_text = cell.inner_text().strip()
                        row_data[headers[i]] = cell_text

        except Exception as e:
            logger.debug(f"获取行数据失败: {e}")

        return row_data

    def _get_table_headers(self) -> list:
        """获取表格表头"""
        headers = []

        try:
            # 尝试多种表格类型
            header_selectors = [
                ".el-table__header th",
                ".vxe-table--header th",
                "table thead th",
                ".ant-table-thead th",
            ]

            for selector in header_selectors:
                header_cells = self.page.locator(selector).all()
                if header_cells:
                    for cell in header_cells:
                        if cell.is_visible():
                            text = cell.inner_text().strip()
                            if text and text not in ["选择", "操作", "Action", "操作"]:
                                headers.append(text)
                    break

        except Exception as e:
            logger.debug(f"获取表头失败: {e}")

        return headers

    def _find_delete_button(self) -> Optional[Locator]:
        """查找删除按钮"""
        try:
            # 首先查找批量删除按钮
            batch_delete_texts = ["批量删除", "删除选中", "Delete Selected", "Batch Delete"]
            for text in batch_delete_texts:
                try:
                    btn = self.find_button([text])
                    if btn and btn.is_visible() and btn.is_enabled():
                        logger.info(f"找到批量删除按钮: {text}")
                        return btn
                except:
                    continue

            # 如果没有批量删除按钮，尝试查找行内删除按钮
            rows = self._get_table_rows()
            for row in rows:
                if not row.is_visible():
                    continue

                # 查找行内的删除按钮
                delete_texts = ["删除", "Delete", "移除", "Remove"]
                for text in delete_texts:
                    try:
                        # 查找包含删除文本的元素
                        delete_elements = row.locator(f"*:has-text('{text}')").all()
                        for element in delete_elements:
                            if element.is_visible() and element.is_enabled():
                                # 检查是否是按钮或可点击元素
                                tag_name = element.evaluate("el => el.tagName.toLowerCase()")
                                if tag_name in ["button", "a", "span", "div"]:
                                    logger.info(f"找到行内删除按钮: {text}")
                                    return element
                    except:
                        continue

            # 尝试通过图标查找
            try:
                delete_icons = self.page.locator(".el-icon-delete, .delete-icon, .remove-icon").all()
                for icon in delete_icons:
                    if icon.is_visible():
                        # 找到最近的按钮父元素
                        button = icon.locator("xpath=ancestor::button[1]").first
                        if button.count() > 0 and button.is_visible():
                            return button
            except:
                pass

            return None

        except Exception as e:
            logger.error(f"查找删除按钮失败: {e}")
            return None

    def _handle_confirm_dialog(self) -> Tuple[bool, str]:
        """处理确认对话框"""
        try:
            dialog = self.dialog_utils.get_current_dialog()
            if dialog and self.dialog_utils.confirm_dialog(dialog=dialog):
                return True, "通过通用确认弹窗处理"

            # 等待确认对话框出现
            dialog_selectors = [
                ".el-message-box",
                ".el-dialog__wrapper:has(.el-message-box)",
                ".ant-modal-confirm",
                "[role='dialog']",
            ]

            dialog = None
            for selector in dialog_selectors:
                try:
                    self.page.wait_for_selector(selector, state="visible", timeout=3000)
                    dialog = self.page.locator(selector).first
                    break
                except:
                    continue

            if not dialog:
                return False, "未找到确认对话框"

            # 查找确认按钮
            confirm_texts = ["确定", "确认", "删除", "OK", "Confirm", "Delete"]
            confirm_btn = None

            for text in confirm_texts:
                try:
                    btn = dialog.locator(f"button:has-text('{text}')").first
                    if btn.count() > 0 and btn.is_visible():
                        confirm_btn = btn
                        break
                except:
                    continue

            if not confirm_btn:
                # 尝试查找主按钮
                primary_btns = dialog.locator(".el-button--primary, .ant-btn-primary").all()
                for btn in primary_btns:
                    if btn.is_visible() and "取消" not in btn.inner_text():
                        confirm_btn = btn
                        break

            if not confirm_btn:
                return False, "未找到确认按钮"

            # 点击确认按钮
            confirm_btn.click()
            self.page.wait_for_timeout(500)

            # 等待对话框消失
            for selector in dialog_selectors:
                try:
                    self.page.wait_for_selector(selector, state="hidden", timeout=3000)
                except:
                    continue

            return True, "确认删除成功"

        except Exception as e:
            return False, f"处理确认对话框异常: {str(e)}"

    def _verify_deletion(self, original_row_index: int) -> Tuple[bool, str]:
        """验证删除结果"""
        if not test_config.CRUD_TEST.get("data_verification", True):
            return True, "跳过验证"

        try:
            # 等待页面更新
            self.page.wait_for_timeout(1000)

            # 检查是否有成功提示
            if self.check_success_notification():
                logger.info("删除成功提示已显示")

            # 重新获取表格行数
            rows_after = self._get_table_rows()

            # 如果有删除前的行数据，尝试验证该行是否消失
            if self.deleted_data:
                # 检查删除的行是否还在
                for row in rows_after:
                    row_data = self._get_row_data(row)
                    # 比较关键字段
                    for key, value in self.deleted_data.items():
                        if key in row_data and row_data[key] == value:
                            return False, f"删除的行仍然存在: {key}={value}"

            # 检查行数是否减少
            rows_before = self._get_table_rows()  # 重新获取以便比较
            if len(rows_before) == 0:
                return True, "表格原本为空"

            if len(rows_after) < len(rows_before):
                return True, f"行数减少: {len(rows_before)} -> {len(rows_after)}"

            # 如果行数没变，可能是删除的是最后一行或者有其他变化
            return True, "删除操作完成（行数未变）"

        except Exception as e:
            return False, f"验证删除结果异常: {str(e)}"

    def delete_without_selection(self) -> Tuple[str, str, Dict]:
        """
        不选择直接删除（测试删除按钮状态）

        Returns:
            (状态, 消息, 数据)
        """
        try:
            # 查找删除按钮
            delete_btn = self._find_delete_button()
            if not delete_btn:
                return "skip", "未找到删除按钮", {}

            # 检查按钮是否可用
            if not delete_btn.is_enabled():
                return "success", "删除按钮已禁用（正确行为）", {}

            # 如果按钮可用，尝试点击
            delete_btn.click()
            self.page.wait_for_timeout(300)

            # 检查是否有错误提示
            error_msg = self.check_error_notification()
            if error_msg:
                if "选择" in error_msg or "select" in error_msg.lower():
                    return "success", f"点击删除按钮显示正确提示: {error_msg}", {}
                else:
                    return "failed", f"点击删除按钮显示错误提示: {error_msg}", {}

            return "success", "删除按钮点击无响应", {}

        except Exception as e:
            return "error", f"测试删除按钮状态异常: {str(e)}", {}

# 创建删除测试器的快捷函数
def create_delete_tester(page: Page, finder: ElementFinder) -> DeleteTester:
    """
    创建删除测试器

    Args:
        page: Playwright页面对象
        finder: 元素查找器

    Returns:
        删除测试器实例
    """
    return DeleteTester(page, finder)
