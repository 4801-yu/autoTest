"""更新业务流程骨架。"""


class UpdateFlow:
    """更新业务流程。"""

    def __init__(self, page, finder, actions, base_test):
        self.page = page
        self.finder = finder
        self.actions = actions
        self.base_test = base_test

    def run(self, case_data):
        """执行更新流程。"""
        # TODO: 等待 DOM 接入，将调用 TableView、DialogView、FormControls 等组件
        return {}
