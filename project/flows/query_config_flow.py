"""查询配置业务流骨架。"""


class QueryConfigFlow:
    """查询配置业务流。"""

    def __init__(self, page, finder, actions, base_test):
        self.page = page
        self.finder = finder
        self.actions = actions
        self.base_test = base_test

    def run(self, case_spec) -> None:
        """执行查询配置流程。"""
        # TODO: 等待 DOM 接入后实现查询配置流程（将调用 QueryPanel、DialogView）
        pass
