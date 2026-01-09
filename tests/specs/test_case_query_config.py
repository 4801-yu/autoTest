"""查询配置用例 CaseSpec 骨架。"""

import pytest

from flows.query_config_flow import QueryConfigFlow
from tests.test_base import BaseTest
from utils.data.case_loader import load_cases
from utils.reports.html_reporter import set_test_context


class TestCaseQueryConfig(BaseTest):
    """查询配置用例测试。"""

    def setup_method(self, method):
        super().setup_method(method)
        self.flow = QueryConfigFlow(self.page, self.finder, self.actions, self)

    @pytest.mark.parametrize("case_data", load_cases("resources/cases/query_config"))
    def test_case_query_config(self, case_data, request):
        work_id = case_data.get("page_key") or case_data.get("query_path") or case_data.get("full_menu", "")
        base_payload = {
            "work_id": work_id,
            "summary": {
                "executed": [],
                "assertions": [],
                "soft_fails": [],
                "errors": [],
            },
            "generated_data": {},
            "page_fields": {
                "form_fields": [],
                "query_fields": [],
                "table_columns": [],
            },
        }
        set_test_context(request.node, work_id, base_payload)

        self.navigate_to(tuple(case_data.get("menu_path", ())), case_data.get("query_path"))
        try:
            result = self.flow.run(case_data)
            self._save_crud_result(result, "case_query_config_result.json")

            data = result.get("data", {})
            payload = {
                "work_id": work_id,
                "summary": {
                    "executed": [result.get("operation", "query_config")],
                    "assertions": [result.get("message", "")],
                    "soft_fails": [],
                    "errors": [] if result.get("status") == "success" else [result.get("message", "")],
                },
                "generated_data": data.get("generated_data") or {},
                "page_fields": base_payload["page_fields"],
            }
            set_test_context(request.node, work_id, payload)
        except Exception as exc:
            base_payload["summary"]["errors"] = [str(exc)]
            set_test_context(request.node, work_id, base_payload)
            raise
