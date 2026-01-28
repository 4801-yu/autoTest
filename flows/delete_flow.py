from __future__ import annotations

from typing import Any, Dict, Optional

from utils.data.factory import DataFactory
from utils.data import data_registry
from utils.logger import get_logger

logger = get_logger("DeleteFlow")


class DeleteFlow:
    def __init__(self, base_test):
        self.base_test = base_test
        self.page = base_test.page
        self.finder = base_test.finder
        self.data_factory = DataFactory()

    def _pick_page_key(self, case_data: Dict[str, Any]) -> str:
        return case_data.get("page_key") or case_data.get("query_path") or case_data.get("full_menu", "")

    def _create_row(self, case_data: Dict[str, Any]) -> Dict[str, str]:
        unique_fields = case_data.get("unique_fields") or data_registry.unique.fields(self._pick_page_key(case_data))
        form_data = self.data_factory.build_data(unique_fields, case_data.get("form") or {})

        create_btn = self.base_test._find_button([case_data.get("create_button_text", "新增")])
        assert create_btn is not None, "未找到新增按钮"
        create_btn.click()

        dialog = self.base_test.dialog_utils.current_root()
        assert dialog is not None, "未找到新增弹窗"
        filled = {}
        for label, value in form_data.items():
            self.base_test.form_utils.fill(dialog, label, value, strict=False)
            filled[label] = value
        assert filled, "表单填充失败：未填入任何字段"

        ok, msg = self.base_test.submit_dialog(wait_refresh=False)
        assert ok, msg

        criteria = self.data_factory.pick_criteria(filled)
        self.base_test.record_unique_hint("|".join([f\"{k}={v}\" for k, v in criteria.items()]))
        self.base_test.after_mutation(\"create\", timeout_ms=12000)

        assert self.base_test.table_utils.find_row(criteria) is not None, f"新增后未找到行: {criteria}"
        return criteria

    def _batch_delete_by_criteria(self, criteria: Dict[str, str]) -> None:
        row_index = self.base_test.table_utils.find_row(criteria)
        assert row_index is not None, f"删除前未找到行: {criteria}"
        self.base_test.table_utils.click_row(row_index)

        delete_btn = self.base_test._find_button(["批量删除", "删除选中", "Delete Selected", "Batch Delete"])
        assert delete_btn is not None, "未找到批量删除按钮"
        delete_btn.click()

        try:
            self.base_test.dialog_utils.confirm()
        except Exception:
            pass

        self.base_test.record_unique_hint("|".join([f\"{k}={v}\" for k, v in criteria.items()]))
        self.base_test.after_mutation(\"delete\", timeout_ms=12000)
        assert self.base_test.table_utils.find_row(criteria) is None, \
            f"删除后仍存在行: {criteria}"

    def run(self, case_data: Dict[str, Any]) -> Dict[str, Any]:
        result = self.base_test._crud_result("delete", "fail", "init", {"case": case_data})
        created_criteria: Optional[Dict[str, str]] = None
        error: Optional[Exception] = None

        try:
            created_criteria = self._create_row(case_data)
            self._batch_delete_by_criteria(created_criteria)

            result = self.base_test._crud_result("delete", "success", "删除成功", {"criteria": created_criteria})
            return result

        except Exception as exc:
            error = exc
            result = self.base_test._crud_result("delete", "fail", str(exc), {"criteria": created_criteria})
            raise

        finally:
            if created_criteria:
                try:
                    if self.base_test.table_utils.find_row(created_criteria) is not None:
                        self._batch_delete_by_criteria(created_criteria)
                except Exception as cleanup_exc:
                    logger.error(f"删除用例清理失败: {cleanup_exc}")
                    if error is None:
                        raise
