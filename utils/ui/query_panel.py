"""UI 查询面板适配层。"""

from utils.ui.form_handler import FormHandler


class QueryPanel:
    """查询面板适配层。"""

    def __init__(self, page, finder, actions, form_handler: FormHandler | None = None):
        self.page = page
        self.finder = finder
        self.actions = actions
        self.form_handler = form_handler

    def set_field(self, label: str, value) -> None:
        """设置查询字段值。"""
        # TODO: 等待 DOM 接入
        pass

    def submit(self) -> None:
        """提交查询。"""
        # TODO: 等待 DOM 接入
        pass

    def reset(self) -> None:
        """重置查询条件。"""
        # TODO: 等待 DOM 接入
        pass

    def wait_for_result(self) -> None:
        """等待查询结果加载。"""
        # TODO: 等待 DOM 接入
        pass
