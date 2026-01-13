"""
模块职责:
    表单断言适配层。

典型使用方式:
    FormAsserts(form_utils).assert_field_value("名称", "示例")

常见失败原因与排查:
    - 表单根节点识别失败或字段标签不匹配
"""

from utils.ui.form_utils import FormUtils


class FormAsserts:
    """表单断言适配层。"""

    def __init__(self, form_utils: FormUtils):
        self.form_utils = form_utils

    def assert_field_visible(self, label: str) -> None:
        """断言字段可见。"""
        root = self.form_utils.probe.locate_query_panel_root()
        if root is None:
            raise AssertionError("未找到表单根节点")
        self.form_utils.get(root, label, strict=False)

    def assert_field_value(self, label: str, expected) -> None:
        """断言字段值。"""
        root = self.form_utils.probe.locate_query_panel_root()
        if root is None:
            raise AssertionError("未找到表单根节点")
        actual = self.form_utils.get(root, label, strict=False)
        if actual != expected:
            raise AssertionError(f"字段值不一致: {label}, expected={expected}, actual={actual}")
