from __future__ import annotations

from typing import Any, Dict, Optional

from utils.logger import get_logger

logger = get_logger("CreateFlow")


class CreateFlow:
    def __init__(self, base_test):
        self.base_test = base_test

    def run(self, form_data: Dict[str, Any], criteria: Dict[str, Any]) -> Dict[str, Any]:
        dialog = self.base_test._dialog_utils().current_root()
        filled_data = {}
        for label, value in form_data.items():
            filled_data[label] = self.base_test._form_utils().fill(dialog, label, value, strict=False)

        submit_success, submit_msg = self.base_test._submit_dialog()
        if not submit_success:
            return {"status": "failed", "message": submit_msg, "filled_data": filled_data}

        self.base_test.waiter.table_ready(timeout_ms=12000)
        row_index = self.base_test._table_utils().find_row(criteria)
        if row_index is None:
            return {"status": "failed", "message": f"未找到新增行: {criteria}", "filled_data": filled_data}
        return {"status": "success", "message": submit_msg, "filled_data": filled_data}
