from __future__ import annotations

from typing import Any, Dict

from utils.logger import get_logger

logger = get_logger("DeleteFlow")


class DeleteFlow:
    def __init__(self, base_test):
        self.base_test = base_test

    def run(self, criteria: Dict[str, Any]) -> Dict[str, Any]:
        row_index = self.base_test._table_utils().find_row(criteria)
        if row_index is None:
            return {"status": "failed", "message": f"未找到待删除行: {criteria}"}

        self.base_test._table_utils().click_row(row_index)
        delete_btn = self.base_test._find_button(["删除", "移除"])
        if delete_btn:
            delete_btn.click()

        self.base_test.waiter.dialog_ready(timeout_ms=8000)
        dialog = self.base_test._dialog_utils().current_root()
        if dialog:
            self.base_test._dialog_utils().confirm(root=dialog)

        self.base_test.waiter.table_ready(timeout_ms=12000)
        if self.base_test._table_utils().find_row(criteria) is not None:
            return {"status": "failed", "message": "删除后仍存在"}
        return {"status": "success", "message": "删除成功"}
