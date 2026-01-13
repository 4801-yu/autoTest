"""表格断言封装。"""
from typing import Any, Dict

from utils.ui.table_utils import TableUtils


class TableAsserts:
    """表格断言工具。"""

    def __init__(self, table_utils: TableUtils) -> None:
        self.table_utils = table_utils

    def assert_first_row_equals(self, expected: Dict[str, Any]) -> None:
        self.table_utils.assert_row_equals(0, expected)
