"""表格断言适配层。"""

from utils.ui.table_utils import TableUtils


class TableAsserts:
    """表格断言适配层。"""

    def __init__(self, table_utils: TableUtils):
        self.table_utils = table_utils

    def assert_has_row(self, criteria: dict) -> None:
        """断言表格存在行。"""
        # TODO: 等待 DOM 接入
        pass

    def assert_row_values(self, row, expected: dict) -> None:
        """断言行值。"""
        # TODO: 等待 DOM 接入
        pass
