"""查询业务流程。"""

from __future__ import annotations

from typing import Any, Dict, Optional

from utils.data.factory import DataFactory
from utils.data.mapping_loader import get_unique_fields_for_page
from utils.logger import get_logger
from utils.ui.query_panel import QueryPanel

logger = get_logger("QueryFlow")


class QueryFlow:
    """查询业务流程。"""

    def __init__(self, base_test):
        self.base_test = base_test
        self.page = base_test.page
        self.finder = base_test.finder
        self.data_factory = DataFactory()
        self.panel: QueryPanel = base_test.query_panel

    def _pick_page_key(self, case_data: Dict[str, Any]) -> str:
        return case_data.get("page_key") or case_data.get("query_path") or case_data.get("full_menu", "")

    def _create_row(self, case_data: Dict[str, Any]) -> Dict[str, str]:
        unique_fields = case_data.get("unique_fields") or get_unique_fields_for_page(self._pick_page_key(case_data))
        form_data = self.data_factory.build_data(unique_fields, case_data.get("form") or {})

        create_btn = self.base_test._find_button([case_data.get("create_button_text", "新增")])
        assert create_btn is not None, "未找到新增按钮"
        create_btn.click()

        dialog_root = self.base_test.dialog_utils.current_root()
        assert dialog_root is not None, "未找到新增弹窗"
        filled = {}
        for key, value in form_data.items():
            self.base_test.form_utils.fill(dialog_root, key, value, strict=False)
            filled[key] = value
        assert filled, "表单填充失败：未填入任何字段"

        ok, msg = self.base_test._submit_dialog()
        assert ok, msg

        self.base_test.wait_for_loading(timeout=12000)
        self.base_test.table_utils.waiter.table_ready(timeout_ms=12000)

        criteria = self.data_factory.pick_criteria(filled)
        assert self.base_test.table_utils.find_row(criteria) is not None, f"新增后未找到行: {criteria}"
        return criteria

    def run(self, case_data: Dict[str, Any]) -> Dict[str, Any]:
        result = self.base_test._crud_result("query", "fail", "init", {"case": case_data})
        created_criteria: Optional[Dict[str, str]] = None
        error: Optional[Exception] = None

        try:
            created_criteria = self._create_row(case_data)
            query_fields = case_data.get("query_fields") or list(created_criteria.keys())[:1]
            assert query_fields, "缺少查询字段"

            for field in query_fields:
                assert field in created_criteria, f"查询字段未包含在创建数据中: {field}"
                self.panel.set(field, created_criteria[field])

            self.panel.submit()
            self.base_test.wait_for_loading(timeout=12000)
            self.base_test.table_utils.waiter.table_ready(timeout_ms=12000)

            assert self.base_test.table_utils.find_row(created_criteria) is not None, \
                f"查询后未找到行: {created_criteria}"

            result = self.base_test._crud_result("query", "success", "查询成功", {"criteria": created_criteria})
            return result

        except Exception as exc:
            error = exc
            result = self.base_test._crud_result("query", "fail", str(exc), {"criteria": created_criteria})
            raise

        finally:
            if created_criteria:
                try:
                    row_index = self.base_test.table_utils.find_row(created_criteria)
                    if row_index is not None:
                        self.base_test.table_utils.click_row(row_index)
                        delete_btn = self.base_test._find_button(["批量删除", "删除选中", "Delete Selected", "Batch Delete"])
                        assert delete_btn is not None, "清理失败：未找到批量删除按钮"
                        delete_btn.click()
                        try:
                            self.base_test.dialog_utils.confirm()
                        except Exception:
                            pass
                        self.base_test.wait_for_loading(timeout=12000)
                        self.base_test.table_utils.waiter.table_ready(timeout_ms=12000)
                except Exception as cleanup_exc:
                    logger.error(f"查询用例清理失败: {cleanup_exc}")
                    if error is None:
                        raise
