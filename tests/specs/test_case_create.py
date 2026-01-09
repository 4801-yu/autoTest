"""新增用例 CaseSpec。"""

from __future__ import annotations

import pytest

from flows.create_flow import CreateFlow
from tests.test_base import BaseTest
from utils.data.case_loader import load_cases


class TestCaseCreate(BaseTest):
    """新增用例测试。"""

    def setup_method(self, method):
        super().setup_method(method)
        self.flow = CreateFlow(self.page, self.finder, self.actions, self)

    @pytest.mark.parametrize("case_data", load_cases("resources/cases/create"))
    def test_case_create(self, case_data):
        self.navigate_to(tuple(case_data.get("menu_path", ())), case_data.get("query_path"))
        result = self.flow.run(case_data)
        self._save_crud_result(result, "case_create_result.json")
