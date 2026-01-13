from __future__ import annotations

from typing import Any, Dict

from utils.logger import get_logger

logger = get_logger("QueryFlow")


class QueryFlow:
    def __init__(self, base_test):
        self.base_test = base_test

    def run(self, form_data: Dict[str, Any], criteria: Dict[str, Any]) -> Dict[str, Any]:
        dialog = self.base_test._dialog_utils().current_root()
        if dialog:
            for label, value in form_data.items():
                self.base_test._form_utils().fill(dialog, label, value, strict=False)

        self.base_test.query_panel.submit()
        self.base_test.waiter.table_ready(timeout_ms=12000)
        if self.base_test._table_utils().find_row(criteria) is None:
            return {"status": "failed", "message": f"未找到行: {criteria}"}
        return {"status": "success", "message": "查询成功"}
