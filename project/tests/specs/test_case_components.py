"""CaseSpec 组件用例骨架。"""

import pytest

from tests.test_base import BaseTest
from project.flows import QueryFlow
from utils.data.case_loader import load_cases


CASES = load_cases("components")


class TestCaseComponents(BaseTest):
    """CaseSpec 组件用例。"""

    @pytest.mark.parametrize("case_spec", CASES)
    def test_case_components(self, case_spec):
        menu_path = tuple(case_spec.get("menu_path", []))
        query_path = case_spec.get("query_path")
        self.navigate_to(menu_path, query_path)

        flow = QueryFlow(self.page, self.finder, self.actions, self)
        flow.run(case_spec)

        result = self._crud_result("components", "todo", "等待 DOM 接入", case_spec)
        self._save_crud_result(result, "case_components.json")
