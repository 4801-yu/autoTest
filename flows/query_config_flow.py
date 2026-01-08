"""查询配置业务流程骨架。"""


class QueryConfigFlow:
    """查询配置业务流程。"""

    def __init__(self, page, finder, actions, base_test):
        self.page = page
        self.finder = finder
        self.actions = actions
        self.base_test = base_test

    def run(self, case_data):
        """执行查询配置流程。"""
        # TODO: 等待 DOM 接入，将调用 QueryPanel、DialogView、TableView 等组件
        return {}
