"""删除业务流骨架。"""


class DeleteFlow:
    """删除业务流。"""

    def __init__(self, page, finder, actions, base_test):
        self.page = page
        self.finder = finder
        self.actions = actions
        self.base_test = base_test

    def run(self, case_spec) -> None:
        """执行删除流程。"""
        # TODO: 等待 DOM 接入后实现删除流程（将调用表格选择、DialogView、NotificationAsserts）
        pass
