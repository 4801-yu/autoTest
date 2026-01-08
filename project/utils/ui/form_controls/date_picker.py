"""日期选择控件适配层。"""

from utils.ui.form_utils import FormUtils
from utils.element.element_finder import ElementFinder


class DatePickerInput:
    """日期选择控件。"""

    def __init__(self, page, finder: ElementFinder, actions):
        self.page = page
        self.finder = finder
        self.actions = actions
        self._form_utils = FormUtils(page, finder, actions)

    def fill(self, value) -> None:
        """选择日期。"""
        # TODO: 等待 DOM 接入后实现日期选择
        pass

    def clear(self) -> None:
        """清空日期。"""
        # TODO: 等待 DOM 接入后实现日期清空
        pass

    def assert_visible(self) -> None:
        """断言控件可见。"""
        # TODO: 等待 DOM 接入后实现可见性断言
        pass
