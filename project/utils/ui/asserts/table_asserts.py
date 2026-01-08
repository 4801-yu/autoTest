"""表格断言适配层。"""

from typing import Dict, Any

from utils.ui.table_utils import TableUtils
from utils.element.element_finder import ElementFinder


class TableAsserts:
    """表格断言适配层。"""

    def __init__(self, page, finder: ElementFinder):
        self.page = page
        self.finder = finder
        self._table_utils = TableUtils(page, finder)

    def assert_row_contains(self, row, expected: Dict[str, Any]) -> None:
        """断言表格行包含预期数据。"""
        # TODO: 等待 DOM 接入后实现表格行断言
        pass
