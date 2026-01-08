"""文本输入控件适配层。"""

from utils.ui.form_handler import FormHandler


class TextInput:
    """文本输入控件。"""

    def __init__(self, form_handler: FormHandler):
        self.form_handler = form_handler

    def fill(self, value) -> None:
        """填写文本。"""
        # TODO: 等待 DOM 接入
        pass

    def clear(self) -> None:
        """清空文本。"""
        # TODO: 等待 DOM 接入
        pass

    def assert_visible(self) -> None:
        """断言控件可见。"""
        # TODO: 等待 DOM 接入
        pass
