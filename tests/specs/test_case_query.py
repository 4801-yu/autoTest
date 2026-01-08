"""查询用例 CaseSpec 骨架。"""

import pytest

from flows.query_flow import QueryFlow
from tests.test_base import BaseTest
from utils.data.case_loader import load_cases


class TestCaseQuery(BaseTest):
    """查询用例测试。"""

    def setup_method(self, method):
        super().setup_method(method)
        self.flow = QueryFlow(self.page, self.finder, self.actions, self)

    @pytest.mark.parametrize("case_data", load_cases("resources/cases/query"))
    def test_case_query(self, case_data):
        self.navigate_to(tuple(case_data.get("menu_path", ())), case_data.get("query_path"))
        result = self.flow.run(case_data)
        self._save_crud_result(result, "case_query_result.json")
