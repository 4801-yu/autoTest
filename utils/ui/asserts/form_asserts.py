"""表单断言封装。"""
from typing import Any

from utils.ui.form_utils import FormUtils


class FormAsserts:
    """表单断言工具。"""

    def __init__(self, form_utils: FormUtils) -> None:
        self.form_utils = form_utils

    def assert_field_equals(self, root, label: str, expected: Any) -> None:
        value = self.form_utils.get(root, label, strict=False)
        assert value == expected, f"字段 {label} 不匹配: 期望 {expected} 实际 {value}"
