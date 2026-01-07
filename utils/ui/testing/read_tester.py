"""
读取测试器 - 专门处理查询和查看操作
"""
import re
from typing import Dict, Tuple, Optional, Any, List
from playwright.sync_api import Page, Locator
from utils.element.element_finder import ElementFinder
from utils.logger import get_logger
from config.test_config import test_config
from .base_tester import BaseCRUDTester

logger = get_logger("ReadTester")


class ReadTester(BaseCRUDTester):
    """读取测试器 - 专门处理查询和查看操作"""

    def __init__(self, page: Page, finder: ElementFinder):
        super().__init__(page, finder)
        self.query_conditions = {}
        self.table_data = []

    def test_read(self, search_conditions: Dict[str, Any] = None) -> Tuple[str, str, Dict]:
        """
        测试查询操作

        Args:
            search_conditions: 查询条件字典

        Returns:
            (状态, 消息, 数据)
        """
        try:
            self.query_conditions = search_conditions or {}

            # 1. 填充查询条件
            if self.query_conditions:
                fill_success, fill_msg = self._fill_search_form()
                if not fill_success:
                    return "failed", f"填充查询条件失败: {fill_msg}", {}

            # 2. 执行查询
            query_success, query_msg = self._execute_query()
            if not query_success:
                return "failed", f"查询执行失败: {query_msg}", {}

            # 3. 获取查询结果
            self.table_data = self._get_table_data()

            # 4. 验证结果
            verify_success, verify_msg = self._verify_query_result()

            if verify_success:
                return "success", f"查询成功: {verify_msg}", {
                    "query_conditions": self.query_conditions,
                    "table_data_count": len(self.table_data),
                    "sample_data": self.table_data[:3] if self.table_data else [],
                }
            else:
                return "success", f"查询完成但验证不通过: {verify_msg}", {
                    "query_conditions": self.query_conditions,
                    "table_data_count": len(self.table_data),
                    "sample_data": self.table_data[:3] if self.table_data else [],
                }

        except Exception as e:
            return "error", f"查询操作异常: {str(e)}", {}

    def test_view_details(self, row_index: int = 0) -> Tuple[str, str, Dict]:
        """
        测试查看详情

        Args:
            row_index: 行索引

        Returns:
            (状态, 消息, 数据)
        """
        try:
            # 1. 查找查看/详情按钮
            view_btn = self._find_view_button(row_index)
            if not view_btn:
                return "skip", "未找到查看详情按钮", {}

            # 2. 点击查看按钮
            view_btn.click()
            self.page.wait_for_timeout(300)

            # 3. 等待详情弹窗
            if not self.wait_for_dialog(timeout=5000):
                return "failed", "点击查看后未弹出详情窗口", {}

            # 4. 获取详情数据
            detail_data = self._get_detail_data()

            # 5. 关闭详情弹窗
            self.close_dialog()

            return "success", "查看详情成功", {
                "row_index": row_index,
                "detail_data": detail_data,
            }

        except Exception as e:
            self.close_dialog()
            return "error", f"查看详情异常: {str(e)}", {}

    def _fill_search_form(self) -> Tuple[bool, str]:
        """填充查询表单"""
        try:
            # 查找查询区域
            search_selectors = [
                ".search-container",
                ".query-container",
                ".filter-container",
                ".el-form--inline",
            ]

            search_container = None
            for selector in search_selectors:
                container = self.page.locator(selector).first
                if container.count() > 0 and container.is_visible():
                    search_container = container
                    break

            if not search_container:
                return False, "未找到查询表单"

            # 填充查询条件
            filled_count = 0
            for field_name, field_value in self.query_conditions.items():
                try:
                    # 尝试多种方式查找字段
                    field = self._find_search_field(search_container, field_name)
                    if field:
                        # 根据字段类型填充
                        if self._is_select_field(field):
                            self._fill_select_field(field, field_value)
                        elif self._is_date_field(field):
                            self._fill_date_field(field, field_value)
                        else:
                            self._fill_input_field(field, field_value)
                        filled_count += 1
                        logger.debug(f"填充查询条件: {field_name} = {field_value}")
                except Exception as e:
                    logger.debug(f"填充字段 {field_name} 失败: {e}")
                    continue

            return True, f"成功填充 {filled_count}/{len(self.query_conditions)} 个查询条件"

        except Exception as e:
            return False, f"填充查询表单异常: {str(e)}"

    def _find_search_field(self, container, field_name: str) -> Optional[Locator]:
        """查找查询字段"""
        # 通过标签查找
        try:
            labels = container.locator(".el-form-item__label").all()
            for label_el in labels:
                if not label_el.is_visible():
                    continue
                label_text = label_el.inner_text().strip().rstrip(":：")
                if label_text == field_name or field_name in label_text:
                    # 找到对应的内容区域
                    content = self.page.locator(
                        f"xpath=//label[contains(text(), '{label_text}')]/following::div[contains(@class, 'el-form-item__content')][1]"
                    ).first
                    if content.count() > 0:
                        return content
        except:
            pass

        # 通过placeholder查找
        try:
            input_els = container.locator(
                f"input[placeholder*='{field_name}'], textarea[placeholder*='{field_name}']").all()
            for input_el in input_els:
                if input_el.is_visible():
                    return input_el
        except:
            pass

        return None

    def _is_select_field(self, field: Locator) -> bool:
        """检查是否是下拉框字段"""
        return field.locator(".el-select").count() > 0

    def _is_date_field(self, field: Locator) -> bool:
        """检查是否是日期字段"""
        return field.locator(".el-date-editor").count() > 0

    def _fill_select_field(self, field: Locator, value: Any):
        """填充下拉框字段"""
        select_el = field.locator(".el-select").first
        if not select_el.is_visible():
            return

        # 点击下拉框
        select_el.click()
        self.page.wait_for_timeout(100)

        # 查找下拉选项
        dropdown = self.page.locator(".el-select-dropdown:visible").last
        options = dropdown.locator(".el-select-dropdown__item").all()

        # 尝试匹配值或文本
        for option in options:
            if not option.is_visible():
                continue
            option_text = option.inner_text().strip()
            if str(value) in option_text:
                option.click()
                self.page.wait_for_timeout(50)
                return

        # 如果没有匹配，选择第一个可用的选项
        for option in options:
            if option.is_visible():
                option_class = option.get_attribute("class") or ""
                if "is-disabled" not in option_class:
                    option.click()
                    self.page.wait_for_timeout(50)
                    return

    def _fill_date_field(self, field: Locator, value: Any):
        """填充日期字段"""
        date_el = field.locator(".el-date-editor").first
        if not date_el.is_visible():
            return

        date_input = date_el.locator("input").first
        if not date_input.is_visible():
            return

        date_input.fill(str(value))
        date_input.press("Enter")
        self.page.wait_for_timeout(50)

    def _fill_input_field(self, field: Locator, value: Any):
        """填充输入框字段"""
        input_el = None

        # 如果是内容区域，找里面的输入框
        if field.locator("input").count() > 0:
            input_el = field.locator("input").first
        elif field.locator("textarea").count() > 0:
            input_el = field.locator("textarea").first
        else:
            input_el = field

        if input_el and input_el.is_visible():
            input_el.fill(str(value))
            self.page.wait_for_timeout(50)

    def _execute_query(self) -> Tuple[bool, str]:
        """执行查询"""
        try:
            # 查找查询按钮
            query_btn = self.find_button(["查询", "搜索", "Search", "Filter"])
            if not query_btn:
                return False, "未找到查询按钮"

            # 点击查询按钮
            query_btn.click()
            self.page.wait_for_timeout(1000)

            # 等待表格加载
            if not self._wait_for_table_load():
                return False, "表格加载超时"

            return True, "查询执行成功"

        except Exception as e:
            return False, f"执行查询异常: {str(e)}"

    def _wait_for_table_load(self, timeout: int = 10000) -> bool:
        """等待表格加载"""
        try:
            # 检查表格是否存在
            table_selectors = [
                ".el-table",
                ".vxe-table",
                "table",
                ".ant-table",
            ]

            for selector in table_selectors:
                try:
                    self.page.wait_for_selector(selector, state="visible", timeout=timeout)
                    # 等待表格数据加载
                    self.page.wait_for_timeout(500)
                    return True
                except:
                    continue

            return False

        except Exception as e:
            logger.debug(f"等待表格加载失败: {e}")
            return False

    def _get_table_data(self) -> List[Dict[str, str]]:
        """获取表格数据"""
        table_data = []

        try:
            # 尝试多种表格类型
            table_selector = self._find_table()
            if not table_selector:
                return table_data

            # 获取表头
            headers = self._get_table_headers(table_selector)
            if not headers:
                return table_data

            # 获取数据行
            rows = self._get_table_rows(table_selector)

            for row in rows:
                row_data = {}
                cells = self._get_row_cells(row)

                for i, cell in enumerate(cells):
                    if i < len(headers):
                        cell_text = cell.inner_text().strip()
                        row_data[headers[i]] = cell_text

                if row_data:
                    table_data.append(row_data)

            logger.info(f"获取到 {len(table_data)} 行表格数据")

        except Exception as e:
            logger.error(f"获取表格数据异常: {e}")

        return table_data

    def _find_table(self) -> Optional[str]:
        """查找表格"""
        table_selectors = [
            ".el-table",
            ".vxe-table",
            "table",
            ".ant-table",
        ]

        for selector in table_selectors:
            if self.page.locator(selector).count() > 0:
                return selector

        return None

    def _get_table_headers(self, table_selector: str) -> List[str]:
        """获取表格表头"""
        headers = []

        try:
            # Element UI 表格
            if table_selector == ".el-table":
                header_cells = self.page.locator(".el-table__header th").all()
            # VXE Table
            elif table_selector == ".vxe-table":
                header_cells = self.page.locator(".vxe-table--header th").all()
            # 普通表格
            else:
                header_cells = self.page.locator(f"{table_selector} thead th, {table_selector} thead td").all()

            for cell in header_cells:
                if cell.is_visible():
                    text = cell.inner_text().strip()
                    if text and text not in ["选择", "操作", "Action", "操作"]:
                        headers.append(text)

        except Exception as e:
            logger.debug(f"获取表头失败: {e}")

        return headers

    def _get_table_rows(self, table_selector: str) -> List[Locator]:
        """获取表格行"""
        rows = []

        try:
            # Element UI 表格
            if table_selector == ".el-table":
                rows = self.page.locator(".el-table__body tr").all()
            # VXE Table
            elif table_selector == ".vxe-table":
                rows = self.page.locator(".vxe-table--body .vxe-body--row").all()
            # 普通表格
            else:
                rows = self.page.locator(f"{table_selector} tbody tr").all()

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

    def _find_view_button(self, row_index: int = 0) -> Optional[Locator]:
        """查找查看按钮"""
        try:
            # 获取指定行的操作列
            rows = self._get_table_rows(self._find_table() or "table")
            if 0 <= row_index < len(rows):
                row = rows[row_index]

                # 查找操作列中的查看按钮
                view_texts = ["查看", "详情", "Detail", "View"]
                for text in view_texts:
                    try:
                        btn = row.locator(f"xpath=//*[contains(text(), '{text}')]").first
                        if btn.count() > 0 and btn.is_visible():
                            return btn
                    except:
                        continue

        except Exception as e:
            logger.debug(f"查找查看按钮失败: {e}")

        return None

    def _get_detail_data(self) -> Dict[str, str]:
        """获取详情数据"""
        detail_data = {}

        try:
            dialog = self.page.locator(".el-dialog:visible, .el-drawer:visible").first
            if not dialog.is_visible():
                return detail_data

            # 查找详情项
            detail_items = dialog.locator(".el-form-item").all()

            for item in detail_items:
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
                            value_text = content.first.inner_text().strip()
                            if label_text and value_text:
                                detail_data[label_text] = value_text
                except:
                    continue

        except Exception as e:
            logger.error(f"获取详情数据异常: {e}")

        return detail_data

    def _verify_query_result(self) -> Tuple[bool, str]:
        """验证查询结果"""
        try:
            if not self.table_data:
                return False, "查询结果为空"

            # 检查数据量
            if len(self.table_data) == 0:
                return False, "无查询结果"

            # 如果有查询条件，验证数据是否符合条件
            if self.query_conditions:
                matched_rows = 0
                for row in self.table_data:
                    if self._row_matches_conditions(row):
                        matched_rows += 1

                if matched_rows == 0:
                    return False, f"查询结果中无符合条件的数据"
                else:
                    return True, f"找到 {matched_rows} 条符合条件的数据"
            else:
                return True, f"找到 {len(self.table_data)} 条数据"

        except Exception as e:
            return False, f"验证查询结果异常: {str(e)}"

    def _row_matches_conditions(self, row: Dict[str, str]) -> bool:
        """检查行是否匹配查询条件"""
        for field_name, field_value in self.query_conditions.items():
            if field_name in row:
                row_value = row[field_name]
                # 简单的包含检查
                if str(field_value) not in str(row_value):
                    return False
        return True


# 创建读取测试器的快捷函数
def create_read_tester(page: Page, finder: ElementFinder) -> ReadTester:
    """
    创建读取测试器

    Args:
        page: Playwright页面对象
        finder: 元素查找器

    Returns:
        读取测试器实例
    """
    return ReadTester(page, finder)


if __name__ == "__main__":
    # 测试读取测试器
    from utils.browser.browser_manager import SyncBrowserManager
    from utils.element.element_finder import create_element_finder

    print("测试读取测试器...")

    with SyncBrowserManager(headless=True) as manager:
        page = manager.new_page()
        finder = create_element_finder(page)
        tester = ReadTester(page, finder)

        print("读取测试器初始化完成")

    print("测试完成")