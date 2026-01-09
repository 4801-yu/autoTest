from __future__ import annotations

from typing import Any, Dict, Optional

from utils.data.factory import DataFactory
from utils.data.mapping_loader import get_unique_fields_for_page
from utils.logger import get_logger
from utils.ui.message_box import MessageBox

logger = get_logger("CreateFlow")


class CreateFlow:
    def __init__(self, page, finder, actions, base_test):
        self.page = page
        self.finder = finder
        self.actions = actions
        self.base_test = base_test
        self.data_factory = DataFactory()
        self.mbox = MessageBox(page)

    def _pick_page_key(self, case_data: Dict[str, Any]) -> str:
        return case_data.get("page_key") or case_data.get("query_path") or case_data.get("full_menu", "")

    def _find_open_button(self, button_text: str) -> None:
        btn = self.base_test._find_button([button_text])
        assert btn is not None, f"未找到新增按钮: {button_text}"
        btn.click()

    def _build_form_data(self, case_data: Dict[str, Any]) -> Dict[str, Any]:
        overrides = case_data.get("form") or {}
        unique_fields = case_data.get("unique_fields") or get_unique_fields_for_page(self._pick_page_key(case_data))
        return self.data_factory.build_data(unique_fields, overrides)

    def _fill_dialog(self, dialog, form_data: Dict[str, Any], case_data: Dict[str, Any]) -> Dict[str, Any]:
        filled = self.base_test._form_handler().fill_form(form_data, container=dialog)
        if len(filled) < case_data.get("min_fill", 1):
            extra = self.base_test._form_handler().fill_form_smart(container=dialog)
            for k, v in extra.items():
                filled.setdefault(k, v)
        return filled

    def _delete_row_by_criteria(self, criteria: Dict[str, str]) -> None:
        row_index = self.base_test._table_utils().find_row_by_data(criteria)
        assert row_index is not None, f"清理失败：未找到行 {criteria}"
        ok = self.base_test._table_utils().select_row(row_index)
        assert ok, "清理失败：勾选删除行失败"
        delete_btn = self.base_test._find_button(["批量删除", "删除选中", "Delete Selected", "Batch Delete"])
        assert delete_btn is not None, "清理失败：未找到批量删除按钮"
        delete_btn.click()
        try:
            self.mbox.wait_visible(timeout=8000)
            self.mbox.click_confirm()
        except Exception:
            pass
        self.base_test.wait_for_loading(timeout=12000)
        self.base_test._table_utils().wait_for_table_load(timeout=12000)
        assert self.base_test._table_utils().find_row_by_data(criteria) is None, "清理失败：删除后仍存在"

    def run(self, case_data: Dict[str, Any]) -> Dict[str, Any]:
        result = self.base_test._crud_result("create", "fail", "init", {"case": case_data})
        created_criteria: Optional[Dict[str, str]] = None
        error: Optional[Exception] = None

        try:
            open_text = case_data.get("open_button_text", "新增")
            self._find_open_button(open_text)

            dialog = self.base_test._dialog_utils().get_current_dialog()
            assert dialog is not None, "未找到新增弹窗"

            form_data = self._build_form_data(case_data)
            filled = self._fill_dialog(dialog, form_data, case_data)
            assert filled, "表单填充失败：未填入任何字段"

            ok, msg = self.base_test._submit_dialog()
            assert ok, msg

            self.base_test.wait_for_loading(timeout=12000)
            self.base_test._table_utils().wait_for_table_load(timeout=12000)

            created_criteria = self.data_factory.pick_criteria(filled)
            row_index = self.base_test._table_utils().find_row_by_data(created_criteria)
            assert row_index is not None, f"新增后未找到行: {created_criteria}"

            result = self.base_test._crud_result("create", "success", "创建成功", {
                "criteria": created_criteria,
                "filled": filled,
            })
            return result

        except Exception as exc:
            error = exc
            result = self.base_test._crud_result("create", "fail", str(exc), {"criteria": created_criteria})
            raise

        finally:
            if created_criteria:
                try:
                    self._delete_row_by_criteria(created_criteria)
                except Exception as cleanup_exc:
                    logger.error(f"创建用例清理失败: {cleanup_exc}")
                    if error is None:
                        raise
