"""断言适配层入口。"""

from .form_asserts import FormAsserts
from .table_asserts import TableAsserts

__all__ = [
    "FormAsserts",
    "TableAsserts",
]
