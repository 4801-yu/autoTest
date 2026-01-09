"""
表格工具 - 专门处理表格相关操作
"""
import time
from typing import Dict, List, Optional, Tuple, Any, Union
from playwright.sync_api import Page, Locator

from utils.element.element_finder import ElementFinder
from utils.logger import get_logger
from config.element_config import element_config
from utils.ui.waiter import Waiter

logger = get_logger("TableUtils")


class TableUtils:
    """表格工具 - 专门处理表格相关操作"""

    def __init__(self, page: Page, finder: ElementFinder):
        """
        初始化表格工具

        Args:
            page: Playwright页面对象
            finder: 元素查找器
        """
        self.page = page
        self.finder = finder

    def get_table_data(self, table_selector: str = None) -> List[Dict[str, str]]:
        """
        获取表格数据

        Args:
            table_selector: 表格选择器，None则自动查找

        Returns:
            表格数据列表
        """
        table = self._find_table(table_selector)
        if not table:
            return []

        try:
            # 获取表头
            headers = self._get_table_headers(table)
            if not headers:
                return []

            # 获取数据行
            rows = self._get_table_rows(table)

            # 提取数据
            table_data = []
            for row in rows:
                if not row.is_visible():
                    continue

                row_data = {}
                cells = self._get_row_cells(row)

                for i, cell in enumerate(cells):
                    if i < len(headers):
                        if cell.is_visible():
                            cell_text = cell.inner_text().strip()
                            row_data[headers[i]] = cell_text

                if row_data:
                    table_data.append(row_data)

            logger.info(f"获取到 {len(table_data)} 行表格数据")
            return table_data

        except Exception as e:
            logger.error(f"获取表格数据异常: {e}")
            return []

    def get_table_data_with_pagination(self, table_selector: str = None,
                                       max_pages: int = 10) -> List[Dict[str, str]]:
        """
        获取带分页的表格数据（自动翻页）

        Args:
            table_selector: 表格选择器
            max_pages: 最大翻页数

        Returns:
            所有页面的表格数据
        """
        all_data = []
        current_page = 1

        while current_page <= max_pages:
            logger.info(f"正在获取第 {current_page} 页数据...")

            # 获取当前页数据
            page_data = self.get_table_data(table_selector)
            if page_data:
                all_data.extend(page_data)

            # 检查是否有下一页
            has_next = self.go_to_next_page()
            if not has_next:
                break

            current_page += 1
            time.sleep(0.5)  # 等待页面加载

        logger.info(f"总共获取到 {len(all_data)} 行数据（{current_page - 1} 页）")
        return all_data

    def find_row_by_data(self, search_data: Dict[str, str],
                         table_selector: str = None) -> Optional[int]:
        """
        根据数据查找行

        Args:
            search_data: 搜索数据字典 {列名: 值}
            table_selector: 表格选择器

        Returns:
            行索引（从0开始），未找到返回None
        """
        table_data = self.get_table_data(table_selector)
        if table_data:
            for i, row_data in enumerate(table_data):
                match = True
                for key, value in search_data.items():
                    if key in row_data:
                        if str(value) not in str(row_data[key]):
                            match = False
                            break
                    else:
                        match = False
                        break

                if match:
                    return i

            return None

        # 兜底：无表头时，按行文本包含匹配
        table = self._find_table(table_selector)
        if not table:
            return None
        rows = self._get_table_rows(table)
        for i, row in enumerate(rows):
            try:
                row_text = row.inner_text().strip()
            except Exception:
                continue
            if all(str(v) in row_text for v in search_data.values()):
                return i

        return None

    def select_row(self, row_index: int, table_selector: str = None) -> bool:
        """
        选择表格行

        Args:
            row_index: 行索引（从0开始）
            table_selector: 表格选择器

        Returns:
            是否选择成功
        """
        try:
            rows = self._get_table_rows(self._find_table(table_selector))

            if row_index < 0 or row_index >= len(rows):
                logger.warning(f"行索引超出范围: {row_index} (总共 {len(rows)} 行)")
                return False

            row = rows[row_index]

            # 查找复选框
            checkbox = row.locator("input[type='checkbox']").first
            if checkbox.count() > 0 and checkbox.is_visible():
                if not checkbox.is_checked():
                    checkbox.check()
                    time.sleep(0.1)
                return True

            # 如果没有复选框，点击行
            row.click()
            time.sleep(0.1)

            # 检查行是否被选中
            row_class = row.get_attribute("class") or ""
            if any(cls in row_class.lower() for cls in ["selected", "current", "checked", "active"]):
                return True

            return False

        except Exception as e:
            logger.error(f"选择行异常: {e}")
            return False

    def select_rows_by_data(self, search_data: Dict[str, str],
                            table_selector: str = None) -> List[int]:
        """
        根据数据选择多行

        Args:
            search_data: 搜索数据字典 {列名: 值}
            table_selector: 表格选择器

        Returns:
            选中的行索引列表
        """
        selected_indices = []
        table_data = self.get_table_data(table_selector)

        for i, row_data in enumerate(table_data):
            match = True
            for key, value in search_data.items():
                if key in row_data:
                    if str(value) not in str(row_data[key]):
                        match = False
                        break
                else:
                    match = False
                    break

            if match:
                if self.select_row(i, table_selector):
                    selected_indices.append(i)

        logger.info(f"根据数据选择了 {len(selected_indices)} 行")
        return selected_indices

    def click_row_action(self, row_index: int, action_text: str,
                         table_selector: str = None) -> bool:
        """
        点击行操作按钮

        Args:
            row_index: 行索引
            action_text: 操作文本（如"编辑", "删除"）
            table_selector: 表格选择器

        Returns:
            是否点击成功
        """
        try:
            rows = self._get_table_rows(self._find_table(table_selector))

            if row_index < 0 or row_index >= len(rows):
                logger.warning(f"行索引超出范围: {row_index}")
                return False

            row = rows[row_index]

            # 查找操作按钮（data-test 优先）
            action_btn = None
            data_test = None
            if action_text in ["编辑", "删除"]:
                data_test = "edit" if action_text == "编辑" else "delete"
            if data_test:
                btn = row.locator(f"[data-test='{data_test}']").first
                if btn.count() > 0 and btn.is_visible():
                    action_btn = btn

            # 方法2: 通过按钮文本查找
            if not action_btn:
                action_elements = row.locator(
                    f"xpath=.//button[.//span[normalize-space()='{action_text}'] or normalize-space()='{action_text}']"
                ).all()
                for element in action_elements:
                    if element.is_visible():
                        action_btn = element
                        break

            # 方法3: 查找操作列
            if not action_btn:
                operation_cells = row.locator("td:has-text('操作'), td:has-text('Action')").all()
                for cell in operation_cells:
                    btn = cell.locator(
                        f"xpath=.//button[.//span[normalize-space()='{action_text}'] or normalize-space()='{action_text}']"
                    ).first
                    if btn.count() > 0 and btn.is_visible():
                        action_btn = btn
                        break

            if not action_btn:
                logger.warning(f"未找到操作按钮: {action_text}")
                return False

            # 点击按钮
            action_btn.click()
            time.sleep(0.2)
            return True

        except Exception as e:
            logger.error(f"点击行操作异常: {e}")
            return False

    def sort_column(self, column_name: str, order: str = "asc",
                    table_selector: str = None) -> bool:
        """
        排序列

        Args:
            column_name: 列名
            order: 排序方式 ("asc" 或 "desc")
            table_selector: 表格选择器

        Returns:
            是否排序成功
        """
        try:
            table = self._find_table(table_selector)
            if not table:
                return False

            # 查找表头单元格
            headers = self._get_table_headers(table)
            if column_name not in headers:
                logger.warning(f"未找到列: {column_name}")
                return False

            column_index = headers.index(column_name)

            # 查找表头单元格
            header_cells = table.locator("th, .el-table__header-cell, .vxe-header--column").all()
            if column_index < len(header_cells):
                header_cell = header_cells[column_index]

                # 点击表头排序
                header_cell.click()
                time.sleep(0.3)

                # 如果需要降序，再点击一次
                if order == "desc":
                    header_cell.click()
                    time.sleep(0.3)

                return True

            return False

        except Exception as e:
            logger.error(f"排序列异常: {e}")
            return False

    def filter_column(self, column_name: str, filter_value: str,
                      table_selector: str = None) -> bool:
        """
        过滤列

        Args:
            column_name: 列名
            filter_value: 过滤值
            table_selector: 表格选择器

        Returns:
            是否过滤成功
        """
        try:
            table = self._find_table(table_selector)
            if not table:
                return False

            # 查找过滤输入框
            # Element UI表格的过滤
            filter_input = table.locator(f"input[placeholder*='{column_name}']").first
            if filter_input.count() == 0:
                # VXE Table过滤
                filter_input = table.locator(f".vxe-header--row input[placeholder*='{column_name}']").first

            if filter_input.count() > 0 and filter_input.is_visible():
                filter_input.fill(filter_value)
                filter_input.press("Enter")
                time.sleep(0.5)
                return True

            return False

        except Exception as e:
            logger.error(f"过滤列异常: {e}")
            return False

    def get_pagination_info(self) -> Dict[str, Any]:
        """
        获取分页信息

        Returns:
            分页信息字典
        """
        pagination_info = {
            "current_page": 1,
            "total_pages": 1,
            "total_items": 0,
            "page_size": 0,
        }

        try:
            # 查找分页组件
            pagination = self.page.locator(".el-pagination, .vxe-pager").first
            if pagination.count() == 0:
                return pagination_info

            # 获取当前页
            current_page_el = pagination.locator(".el-pager .active, .vxe-pager--active").first
            if current_page_el.count() > 0:
                current_page_text = current_page_el.inner_text().strip()
                if current_page_text.isdigit():
                    pagination_info["current_page"] = int(current_page_text)

            # 获取总页数
            total_pages_text = pagination.inner_text()
            import re
            total_match = re.search(r'共\s*(\d+)\s*页', total_pages_text)
            if total_match:
                pagination_info["total_pages"] = int(total_match.group(1))

            # 获取总条数
            total_match = re.search(r'共\s*(\d+)\s*条', total_pages_text)
            if total_match:
                pagination_info["total_items"] = int(total_match.group(1))

            # 获取每页条数
            page_size_el = pagination.locator(".el-pagination__sizes select").first
            if page_size_el.count() > 0:
                page_size_text = page_size_el.input_value()
                if page_size_text.isdigit():
                    pagination_info["page_size"] = int(page_size_text)

            return pagination_info

        except Exception as e:
            logger.debug(f"获取分页信息异常: {e}")
            return pagination_info

    def go_to_next_page(self) -> bool:
        """
        跳转到下一页

        Returns:
            是否有下一页
        """
        try:
            # 查找下一页按钮
            next_btn = self.page.locator(".el-pagination .btn-next:not(.disabled), "
                                         ".vxe-pager--next-btn:not(.is-disabled)").first
            if next_btn.count() > 0 and next_btn.is_visible():
                next_btn.click()
                time.sleep(0.5)
                return True

            return False

        except Exception as e:
            logger.debug(f"跳转下一页异常: {e}")
            return False

    def go_to_previous_page(self) -> bool:
        """
        跳转到上一页

        Returns:
            是否有上一页
        """
        try:
            # 查找上一页按钮
            prev_btn = self.page.locator(".el-pagination .btn-prev:not(.disabled), "
                                         ".vxe-pager--prev-btn:not(.is-disabled)").first
            if prev_btn.count() > 0 and prev_btn.is_visible():
                prev_btn.click()
                time.sleep(0.5)
                return True

            return False

        except Exception as e:
            logger.debug(f"跳转上一页异常: {e}")
            return False

    def go_to_page(self, page_number: int) -> bool:
        """
        跳转到指定页

        Args:
            page_number: 页码

        Returns:
            是否跳转成功
        """
        try:
            # 查找页码按钮
            page_btn = self.page.locator(f".el-pager li:has-text('{page_number}'), "
                                         f".vxe-pager--num-btn:has-text('{page_number}')").first
            if page_btn.count() > 0 and page_btn.is_visible():
                page_btn.click()
                time.sleep(0.5)
                return True

            # 如果找不到，尝试输入跳转
            jumper = self.page.locator(".el-pagination__jump input").first
            if jumper.count() > 0 and jumper.is_visible():
                jumper.fill(str(page_number))
                jumper.press("Enter")
                time.sleep(0.5)
                return True

            return False

        except Exception as e:
            logger.error(f"跳转到指定页异常: {e}")
            return False

    def set_page_size(self, page_size: int) -> bool:
        """
        设置每页显示条数

        Args:
            page_size: 每页条数

        Returns:
            是否设置成功
        """
        try:
            # 查找每页条数选择器
            size_select = self.page.locator(".el-pagination__sizes .el-select").first
            if size_select.count() > 0 and size_select.is_visible():
                size_select.click()
                time.sleep(0.1)

                # 查找下拉选项
                dropdown = self.page.locator(".el-select-dropdown:visible").last
                options = dropdown.locator(".el-select-dropdown__item").all()

                for option in options:
                    if option.is_visible():
                        option_text = option.inner_text().strip()
                        if option_text == str(page_size):
                            option.click()
                            time.sleep(0.5)
                            return True

            return False

        except Exception as e:
            logger.error(f"设置每页条数异常: {e}")
            return False

    def export_table(self, export_type: str = "excel") -> bool:
        """
        导出表格

        Args:
            export_type: 导出类型 ("excel", "csv", "pdf")

        Returns:
            是否导出成功
        """
        try:
            # 查找导出按钮
            export_texts = {
                "excel": ["导出Excel", "导出", "Export Excel", "Export"],
                "csv": ["导出CSV", "Export CSV"],
                "pdf": ["导出PDF", "Export PDF"],
            }

            export_btn = None
            for text in export_texts.get(export_type, ["导出"]):
                btn = self.finder.find_button(text)
                if btn:
                    export_btn = btn
                    break

            if not export_btn:
                logger.warning(f"未找到{export_type}导出按钮")
                return False

            # 点击导出按钮
            export_btn.click()
            time.sleep(1)

            # 检查是否开始下载
            # 这里可以添加下载验证逻辑

            return True

        except Exception as e:
            logger.error(f"导出表格异常: {e}")
            return False

    def _find_table(self, selector: str = None) -> Optional[Locator]:
        """查找表格"""
        if selector:
            table = self.page.locator(selector).first
            if table.count() > 0:
                return table

        # 自动查找表格
        table_selectors = [
            ".el-table",
            ".vxe-table",
            "table",
            ".ant-table",
        ]

        for table_selector in table_selectors:
            table = self.page.locator(table_selector).first
            if table.count() > 0 and table.is_visible():
                return table

        return None

    def _get_table_headers(self, table: Locator) -> List[str]:
        """获取表格表头"""
        headers = []

        try:
            class_name = table.get_attribute("class") or ""
            # Element UI表格
            if "el-table" in class_name:
                header_cells = table.locator(".el-table__header th").all()
            # VXE Table
            elif "vxe-table" in class_name:
                header_cells = table.locator(".vxe-table--header th").all()
            # 普通表格
            else:
                header_cells = table.locator("thead th, thead td").all()

            for cell in header_cells:
                if cell.is_visible():
                    text = cell.inner_text().strip()
                    # 过滤掉操作列和选择列
                    if text and text not in ["操作", "Action", "选择", "Selection"]:
                        headers.append(text)

        except Exception as e:
            logger.debug(f"获取表头失败: {e}")

        return headers

    def _get_table_rows(self, table: Locator) -> List[Locator]:
        """获取表格行"""
        rows = []

        try:
            class_name = table.get_attribute("class") or ""
            # Element UI表格
            if "el-table" in class_name:
                rows = table.locator(".el-table__body tr").all()
            # VXE Table
            elif "vxe-table" in class_name:
                rows = table.locator(".vxe-table--body .vxe-body--row").all()
            # 普通表格
            else:
                rows = table.locator("tbody tr").all()

        except Exception as e:
            logger.debug(f"获取表格行失败: {e}")

        return rows

    def _get_row_cells(self, row: Locator) -> List[Locator]:
        """获取行单元格"""
        cells = []

        try:
            # 不同的表格结构
            cell_selectors = [
                "td",
                ".el-table__cell",
                ".vxe-cell",
                ".ant-table-cell",
            ]

            for selector in cell_selectors:
                row_cells = row.locator(selector).all()
                if row_cells:
                    cells = row_cells
                    break

        except Exception as e:
            logger.debug(f"获取行单元格失败: {e}")

        return cells

    def wait_for_table_load(self, timeout: int = 10000) -> bool:
        """
        等待表格加载完成

        Args:
            timeout: 超时时间（毫秒）

        Returns:
            是否加载完成
        """
        return Waiter(self.page).wait_for_table_loading(timeout=timeout)


# 创建表格工具的快捷函数
def create_table_utils(page: Page, finder: ElementFinder) -> TableUtils:
    """
    创建表格工具

    Args:
        page: Playwright页面对象
        finder: 元素查找器

    Returns:
        表格工具实例
    """
    return TableUtils(page, finder)
