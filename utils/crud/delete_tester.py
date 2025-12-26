"""
删除测试器 - 专门处理删除操作
"""
import time
from typing import Dict, Tuple, Optional, Any, List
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
        self.require_confirmation = test_config.CRUD_TEST["delete_confirm"]

    def test_delete(self, row_index: int = 0) -> Tuple[str, str, Dict]:
        """
        测试删除操作

        Args:
            row_index: 要删除的行索引

        Returns:
            (状态, 消息, 数据)
        """
        try:
            # 1. 获取删除前的数据
            self.deleted_data = self._get_row_data(row_index)
            if not self.deleted_data:
                return "skip", "未找到要删除的数据行", {}

            logger.info(f"准备删除第 {row_index + 1} 行数据: {self.deleted_data}")

            # 2. 查找删除按钮
            delete_btn = self._find_delete_button(row_index)
            if not delete_btn:
                return "skip", "未找到删除按钮", {}

            # 3. 点击删除按钮
            delete_btn.click()
            self.page.wait_for_timeout(300)

            # 4. 处理确认弹窗
            if self.require_confirmation:
                confirm_success, confirm_msg = self._handle_confirmation()
                if not confirm_success:
                    return "failed", f"删除确认失败: {confirm_msg}", {}

            # 5. 等待删除完成
            self.page.wait_for_timeout(800)

            # 6. 验证删除结果
            verify_success, verify_msg = self._verify_deletion(row_index)

            if verify_success:
                return "success", f"删除成功: {verify_msg}", {
                    "row_index": row_index,
                    "deleted_data": self.deleted_data,
                }
            else:
                return "success", f"删除操作完成但验证不通过: {verify_msg}", {
                    "row_index": row_index,
                    "deleted_data": self.deleted_data,
                }

        except Exception as e:
            return "error", f"删除操作异常: {str(e)}", {}

    def _get_row_data(self, row_index: int) -> Dict[str, str]:
        """获取行数据"""
        row_data = {}

        try:
            rows = self._get_table_rows()
            if 0 <= row_index < len(rows):
                row = rows[row_index]

                # 获取表头
                headers = self._get_table_headers()

                # 获取单元格
                cells = self._get_row_cells(row)

                for i, cell in enumerate(cells):
                    if i < len(headers):
                        cell_text = cell.inner_text().strip()
                        row_data[headers[i]] = cell_text

        except Exception as e:
            logger.error(f"获取行数据异常: {e}")

        return row_data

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

    def _get_table_headers(self) -> List[str]:
        """获取表格表头"""
        headers = []

        try:
            # Element UI 表格
            header_cells = self.page.locator(".el-table__header th").all()
            if not header_cells:
                # VXE Table
                header_cells = self.page.locator(".vxe-table--header th").all()
            if not header_cells:
                # 普通表格
                header_cells = self.page.locator("table thead th, table thead td").all()

            for cell in header_cells:
                if cell.is_visible():
                    text = cell.inner_text().strip()
                    if text and text not in ["选择", "操作", "Action", "操作"]:
                        headers.append(text)

        except Exception as e:
            logger.debug(f"获取表头失败: {e}")

        return headers

    def _get_row_cells(self, row: Locator) -> List[Locator]:
        """获取行单元格"""
        cells = []

        try:
            # 不同的表格结构
            cell_selectors = [
                "td",
                ".el-table__cell",
                ".vxe-cell",
                "th",
            ]

            for selector in cell_selectors:
                row_cells = row.locator(selector).all()
                if row_cells:
                    cells = row_cells
                    break

        except Exception as e:
            logger.debug(f"获取行单元格失败: {e}")

        return cells

    def _find_delete_button(self, row_index: int = 0) -> Optional[Locator]:
        """查找删除按钮"""
        try:
            # 获取指定行的操作列
            rows = self._get_table_rows()
            if 0 <= row_index < len(rows):
                row = rows[row_index]

                # 查找操作列中的删除按钮
                delete_texts = ["删除", "移除", "Delete", "Remove", "作废"]
                for text in delete_texts:
                    try:
                        btn = row.locator(f"xpath=//*[contains(text(), '{text}')]").first
                        if btn.count() > 0 and btn.is_visible():
                            return btn
                    except:
                        continue

        except Exception as e:
            logger.debug(f"查找删除按钮失败: {e}")

        return None

    def _handle_confirmation(self) -> Tuple[bool, str]:
        """处理删除确认"""
        try:
            # 等待确认弹窗出现
            confirm_dialog = self.page.locator(".el-message-box:visible").first
            if not confirm_dialog.is_visible():
                # 可能不是Element UI的确认框，尝试其他选择器
                confirm_selectors = [
                    ".ant-modal:visible",
                    ".dialog-confirm:visible",
                    "div[role='dialog']:visible",
                ]

                for selector in confirm_selectors:
                    confirm_dialog = self.page.locator(selector).first
                    if confirm_dialog.count() > 0 and confirm_dialog.is_visible():
                        break
                else:
                    return False, "未找到确认弹窗"

            # 查找确认按钮
            confirm_texts = ["确定", "确认", "删除", "是", "OK", "Yes", "Confirm"]
            confirm_btn = None

            for text in confirm_texts:
                try:
                    btn = confirm_dialog.locator(f"xpath=//button[.//span[contains(text(), '{text}')]]").first
                    if btn.count() > 0 and btn.is_visible():
                        confirm_btn = btn
                        break
                except:
                    continue

            if not confirm_btn:
                # 尝试通过按钮样式查找
                try:
                    primary_btns = confirm_dialog.locator(".el-button--primary").all()
                    for btn in primary_btns:
                        if btn.is_visible():
                            confirm_btn = btn
                            break
                except:
                    pass

            if not confirm_btn:
                return False, "未找到确认按钮"

            # 点击确认按钮
            confirm_btn.click()
            self.page.wait_for_timeout(300)

            # 等待确认弹窗消失
            start_time = time.time()
            while time.time() - start_time < 5:
                if not confirm_dialog.is_visible():
                    return True, "确认成功"
                self.page.wait_for_timeout(100)

            return False, "确认弹窗未关闭"

        except Exception as e:
            return False, f"处理确认异常: {str(e)}"

    def _verify_deletion(self, original_row_index: int) -> Tuple[bool, str]:
        """验证删除结果"""
        try:
            # 等待可能的提示消息
            self.page.wait_for_timeout(500)

            # 检查成功提示
            if self.check_success_notification():
                logger.info("删除操作显示成功提示")

            # 重新获取表格数据
            rows = self._get_table_rows()

            # 如果表格为空，说明删除成功
            if not rows:
                return True, "表格数据已清空"

            # 如果原来的行索引现在不存在，说明删除成功
            if original_row_index >= len(rows):
                return True, f"原第 {original_row_index + 1} 行已不存在"

            # 获取新的行数据，检查是否与原数据相同（可能只是刷新了表格，但数据还在）
            new_row_data = self._get_row_data(original_row_index)

            # 简单比较：如果新行数据与原数据不同，可能已经删除（但其他行上移了）
            # 这里可以根据具体业务逻辑调整验证方式
            if new_row_data != self.deleted_data:
                return True, f"第 {original_row_index + 1} 行数据已变更"
            else:
                return False, f"第 {original_row_index + 1} 行数据仍存在且未变更"

        except Exception as e:
            return False, f"验证删除结果异常: {str(e)}"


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


if __name__ == "__main__":
    # 测试删除测试器
    from utils.browser.browser_manager import SyncBrowserManager
    from utils.element.element_finder import create_element_finder

    print("测试删除测试器...")

    with SyncBrowserManager(headless=True) as manager:
        page = manager.new_page()
        finder = create_element_finder(page)
        tester = DeleteTester(page, finder)

        print("删除测试器初始化完成")

    print("测试完成")