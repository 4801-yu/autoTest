"""
模块职责:
    表格断言适配层。

典型使用方式:
    TableAsserts(table_utils).assert_has_row({"名称": "示例"})

常见失败原因与排查:
    - 表头与数据未对齐或表格尚未渲染完成
"""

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
