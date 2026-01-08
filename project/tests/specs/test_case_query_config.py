"""CaseSpec 查询配置用例骨架。"""

import pytest

from tests.test_base import BaseTest
from project.flows import QueryConfigFlow
from utils.data.case_loader import load_cases


CASES = load_cases("query_config")


class TestCaseQueryConfig(BaseTest):
    """CaseSpec 查询配置用例。"""

    @pytest.mark.parametrize("case_spec", CASES)
    def test_case_query_config(self, case_spec):
        menu_path = tuple(case_spec.get("menu_path", []))
        query_path = case_spec.get("query_path")
        self.navigate_to(menu_path, query_path)

        flow = QueryConfigFlow(self.page, self.finder, self.actions, self)
        flow.run(case_spec)

        result = self._crud_result("query_config", "todo", "等待 DOM 接入", case_spec)
        self._save_crud_result(result, "case_query_config.json")
