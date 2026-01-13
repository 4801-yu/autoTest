"""
模块职责:
    UI 断言适配层导出。

典型使用方式:
    from utils.ui.asserts import FormAsserts, TableAsserts

常见失败原因与排查:
    - 断言依赖的 FormUtils/TableUtils 未正确初始化
"""

from .form_asserts import FormAsserts
from .table_asserts import TableAsserts

__all__ = [
    "FormAsserts",
    "TableAsserts",
]
