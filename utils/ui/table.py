"""UI 表格视图适配层。"""

from utils.ui.table_utils import TableUtils


class TableView:
    """表格视图适配层。"""

    def __init__(self, table_utils: TableUtils):
        self.table_utils = table_utils

    def wait_loaded(self) -> None:
        """等待表格加载完成。"""
        # TODO: 等待 DOM 接入
        pass

    def first_row(self):
        """获取首行。"""
        # TODO: 等待 DOM 接入
        pass

    def find_row(self, criteria: dict):
        """根据条件查找行。"""
        # TODO: 等待 DOM 接入
        pass

    def assert_row_contains(self, row, expected: dict) -> None:
        """断言行内容包含期望值。"""
        # TODO: 等待 DOM 接入
        pass
