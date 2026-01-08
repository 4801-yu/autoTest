"""文本输入控件适配层。"""

from utils.ui.form_utils import FormUtils
from utils.element.element_finder import ElementFinder


class TextInput:
    """文本输入控件。"""

    def __init__(self, page, finder: ElementFinder, actions):
        self.page = page
        self.finder = finder
        self.actions = actions
        self._form_utils = FormUtils(page, finder, actions)

    def fill(self, value) -> None:
        """填充文本。"""
        # TODO: 等待 DOM 接入后实现文本输入
        pass

    def clear(self) -> None:
        """清空文本。"""
        # TODO: 等待 DOM 接入后实现文本清空
        pass

    def assert_visible(self) -> None:
        """断言控件可见。"""
        # TODO: 等待 DOM 接入后实现可见性断言
        pass
