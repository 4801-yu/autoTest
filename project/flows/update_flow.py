"""更新业务流骨架。"""


class UpdateFlow:
    """更新业务流。"""

    def __init__(self, page, finder, actions, base_test):
        self.page = page
        self.finder = finder
        self.actions = actions
        self.base_test = base_test

    def run(self, case_spec) -> None:
        """执行更新流程。"""
        # TODO: 等待 DOM 接入后实现更新流程（将调用表格选择、表单控件、DialogView）
        pass
