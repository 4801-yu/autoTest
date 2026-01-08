"""查询配置用例 CaseSpec 骨架。"""

import pytest

from flows.query_config_flow import QueryConfigFlow
from tests.test_base import BaseTest
from utils.data.case_loader import load_cases


class TestCaseQueryConfig(BaseTest):
    """查询配置用例测试。"""

    def setup_method(self, method):
        super().setup_method(method)
        self.flow = QueryConfigFlow(self.page, self.finder, self.actions, self)

    @pytest.mark.parametrize("case_data", load_cases("resources/cases/query_config"))
    def test_case_query_config(self, case_data):
        self.navigate_to(tuple(case_data.get("menu_path", ())), case_data.get("query_path"))
        result = self.flow.run(case_data)
        self._save_crud_result(result, "case_query_config_result.json")
