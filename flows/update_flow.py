from __future__ import annotations

from typing import Any, Dict

from utils.logger import get_logger

logger = get_logger("UpdateFlow")


class UpdateFlow:
    def __init__(self, base_test):
        self.base_test = base_test

    def run(self, criteria: Dict[str, Any], form_data: Dict[str, Any]) -> Dict[str, Any]:
        row_index = self.base_test._table_utils().find_row(criteria)
        if row_index is None:
            return {"status": "failed", "message": f"未找到待更新行: {criteria}"}

        self.base_test._table_utils().click_row(row_index)
        edit_btn = self.base_test._find_button(["编辑", "修改"])
        if edit_btn:
            edit_btn.click()

        self.base_test.waiter.dialog_ready(timeout_ms=12000)
        dialog = self.base_test._dialog_utils().current_root()

        filled_data = {}
        for label, value in form_data.items():
            filled_data[label] = self.base_test._form_utils().fill(dialog, label, value, strict=False)

        submit_success, submit_msg = self.base_test._submit_dialog()
        if not submit_success:
            return {"status": "failed", "message": submit_msg, "filled_data": filled_data}

        self.base_test.waiter.table_ready(timeout_ms=12000)
        return {"status": "success", "message": submit_msg, "filled_data": filled_data}
