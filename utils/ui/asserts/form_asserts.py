"""表单断言适配层。"""

from utils.ui.form_handler import FormHandler


class FormAsserts:
    """表单断言适配层。"""

    def __init__(self, form_handler: FormHandler):
        self.form_handler = form_handler

    def assert_field_visible(self, label: str) -> None:
        """断言字段可见。"""
        # TODO: 等待 DOM 接入
        pass

    def assert_field_value(self, label: str, expected) -> None:
        """断言字段值。"""
        # TODO: 等待 DOM 接入
        pass
