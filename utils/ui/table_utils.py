"""
表格工具 - 专门处理表格相关操作
"""
import time
from dataclasses import dataclass
from typing import Dict, List, Optional, Any, Union
from playwright.sync_api import Page, Locator

from utils.element.element_finder import ElementFinder
from utils.logger import get_logger
from config.element_config import element_config
from utils.ui.waiter import Waiter
from config.test_config import test_config

logger = get_logger("TableUtils")


@dataclass(frozen=True)
class ColumnMeta:
    headers: List[str]
    name_to_key: Dict[str, str]
    key_to_index: Dict[str, int]
    key_to_name: Dict[str, str]

    def key_of(self, col_name: str) -> Optional[str]:
        return self.name_to_key.get(col_name)

    def index_of(self, col_name: str) -> Optional[int]:
        key = self.key_of(col_name)
        return None if key is None else self.key_to_index.get(key)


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

    def get_table_data(self, table_selector: Union[str, Locator, None] = None) -> List[Dict[str, str]]:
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
            meta = self.get_column_meta(table)
            rows = self._get_table_rows(table)
            table_data = []

            for row in rows:
                if not row.is_visible():
                    continue

                row_data = {h: self.get_cell_text_by_colname(row, meta, h) for h in meta.headers}

                if any(value for value in row_data.values()):
                    table_data.append(row_data)

            logger.info(f"获取到 {len(table_data)} 行表格数据")
            return table_data

        except Exception as e:
            logger.error(f"获取表格数据异常: {e}")
            return []

    def get_column_meta(self, table: Locator) -> ColumnMeta:
        """
        统一产出 ColumnMeta：
        - vxe：key=th[colid]
        - 非 vxe：key=idx_{i}
        """
        headers: List[str] = []
        name_to_key: Dict[str, str] = {}
        key_to_index: Dict[str, int] = {}
        key_to_name: Dict[str, str] = {}

        header_cells = self._get_header_cells(table)

        for idx, header in enumerate(header_cells):
            if not header.is_visible():
                continue

            text = (header.inner_text() or "").strip()
            if not text:
                text = f"__col_{idx}__"

            if text in {"操作", "选择", "Action", "Selection"}:
                pass

            colid = (header.get_attribute("colid") or "").strip()
            key = colid if colid else f"idx_{idx}"

            headers.append(text)
            name_to_key[text] = key
            key_to_index[key] = idx
            key_to_name[key] = text

        return ColumnMeta(
            headers=headers,
            name_to_key=name_to_key,
            key_to_index=key_to_index,
            key_to_name=key_to_name,
        )

    def _get_header_cells(self, table: Locator) -> List[Locator]:
        """
        尝试返回 header cell 列表（按可视列顺序）。
        vxe: th[colid] 常见；也可能是 th 不带 colid（少见）
        非vxe: th
        """
        vxe_th = table.locator(".vxe-table--header th").all()
        if vxe_th:
            return vxe_th

        normal_th = table.locator("thead th").all()
        if normal_th:
            return normal_th

        return table.locator("th").all()

    def _get_row_cells_unified(self, row: Locator) -> List[Locator]:
        """
        统一行 cell 抽取：优先 td，否则退回 .cell 类结构
        """
        tds = row.locator("td").all()
        if tds:
            return tds
        return row.locator(".el-table__cell, .vxe-body--column").all()

    def get_cell_text_by_colname(
        self,
        row: Locator,
        meta: ColumnMeta,
        col_name: str,
    ) -> str:
        key = meta.key_of(col_name)
        if not key:
            return ""

        cell_by_colid = row.locator(f"td[colid='{key}']")
        if cell_by_colid.count() > 0:
            return (cell_by_colid.first.inner_text() or "").strip()

        idx = meta.key_to_index.get(key)
        if idx is None:
            return ""

        cells = self._get_row_cells_unified(row)
        if idx >= len(cells):
            return ""
        return (cells[idx].inner_text() or "").strip()

    def get_row_values_by_colnames(
        self,
        row: Locator,
        meta: ColumnMeta,
        col_names: List[str],
    ) -> Dict[str, str]:
        return {col: self.get_cell_text_by_colname(row, meta, col) for col in col_names}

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

            # vxe-table：行内复选框（无 input），必须在 row 范围内定位，避免点到表头全选
            vxe_checkbox = row.locator("span.vxe-cell--checkbox").first
            if vxe_checkbox.count() > 0 and vxe_checkbox.is_visible():
                vxe_icon = vxe_checkbox.locator("span.vxe-checkbox--icon").first
                checkbox_class = vxe_checkbox.get_attribute("class") or ""
                icon_class = vxe_icon.get_attribute("class") or ""
                is_checked = ("is--checked" in checkbox_class) or ("vxe-table-icon-checkbox-checked-fill" in icon_class)
                if not is_checked:
                    if vxe_checkbox.is_visible():
                        vxe_checkbox.click()
                    elif vxe_icon.count() > 0 and vxe_icon.is_visible():
                        vxe_icon.click()
                    time.sleep(0.05)
                    checkbox_class = vxe_checkbox.get_attribute("class") or ""
                    icon_class = vxe_icon.get_attribute("class") or ""
                    is_checked = ("is--checked" in checkbox_class) or (
                        "vxe-table-icon-checkbox-checked-fill" in icon_class
                    )
                if not is_checked:
                    logger.warning(
                        f"vxe 行勾选失败: row={row_index}, checkbox_class={checkbox_class}, icon_class={icon_class}"
                    )
                    return False
                return True

            # 非 vxe-table：input checkbox
            checkbox = row.locator("input[type='checkbox']").first
            if checkbox.count() > 0 and checkbox.is_visible():
                if not checkbox.is_checked():
                    checkbox.check()
                    time.sleep(0.1)
                return True

            # 如果没有复选框，点击行
            logger.warning("未找到行内复选框，回退为点击行选择")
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
            if action_text in ["删除", "Delete"] and not test_config.ENABLE_ROW_DELETE:
                logger.info("行内删除入口已禁用，跳过行内删除按钮点击")
                return False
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

    def _find_table(self, selector: Union[str, Locator, None] = None) -> Optional[Locator]:
        """查找表格"""
        if isinstance(selector, Locator):
            return selector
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
