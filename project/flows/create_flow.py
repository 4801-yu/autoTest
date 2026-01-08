"""新增业务流骨架。"""


class CreateFlow:
    """新增业务流。"""

    def __init__(self, page, finder, actions, base_test):
        self.page = page
        self.finder = finder
        self.actions = actions
        self.base_test = base_test

    def run(self, case_spec) -> None:
        """执行新增流程。"""
        # TODO: 等待 DOM 接入后实现新增流程（将调用表单控件、DialogView、NotificationAsserts）
        pass
