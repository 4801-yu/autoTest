"""表单断言适配层。"""

from typing import Dict, Any

from utils.ui.form_utils import FormUtils
from utils.element.element_finder import ElementFinder


class FormAsserts:
    """表单断言适配层。"""

    def __init__(self, page, finder: ElementFinder, actions):
        self.page = page
        self.finder = finder
        self.actions = actions
        self._form_utils = FormUtils(page, finder, actions)

    def assert_fields(self, expected: Dict[str, Any]) -> None:
        """断言表单字段值。"""
        # TODO: 等待 DOM 接入后实现表单字段断言
        pass
