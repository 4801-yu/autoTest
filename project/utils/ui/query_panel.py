"""查询面板适配层。"""

from utils.ui.form_handler import FormHandler
from utils.element.element_finder import ElementFinder


class QueryPanel:
    """查询面板适配层。"""

    def __init__(self, page, finder: ElementFinder, actions):
        self.page = page
        self.finder = finder
        self.actions = actions
        self._form_handler = FormHandler(page, finder, actions)

    def set_field(self, label: str, value) -> None:
        """设置查询字段。"""
        # TODO: 等待 DOM 接入后实现查询字段设置
        pass

    def submit(self) -> None:
        """提交查询。"""
        # TODO: 等待 DOM 接入后实现查询提交
        pass

    def reset(self) -> None:
        """重置查询条件。"""
        # TODO: 等待 DOM 接入后实现查询重置
        pass

    def wait_for_result(self) -> None:
        """等待查询结果。"""
        # TODO: 等待 DOM 接入后实现结果等待
        pass
