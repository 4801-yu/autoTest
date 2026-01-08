"""表格视图适配层。"""

from typing import Dict, Any

from utils.ui.table_utils import TableUtils
from utils.element.element_finder import ElementFinder


class TableView:
    """表格视图适配层。"""

    def __init__(self, page, finder: ElementFinder):
        self.page = page
        self.finder = finder
        self._table_utils = TableUtils(page, finder)

    def wait_loaded(self) -> None:
        """等待表格加载完成。"""
        # TODO: 等待 DOM 接入后实现表格加载等待
        pass

    def first_row(self):
        """获取首行数据。"""
        # TODO: 等待 DOM 接入后实现首行获取
        pass

    def find_row(self, criteria: Dict[str, Any]):
        """按条件查找行。"""
        # TODO: 等待 DOM 接入后实现按条件查找行
        pass

    def assert_row_contains(self, row, expected: Dict[str, Any]) -> None:
        """断言行包含预期数据。"""
        # TODO: 等待 DOM 接入后实现行数据断言
        pass
