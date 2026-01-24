from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

from utils.helpers import ActionFailedError

from tests.smoke.events.event_handlers import STATUS_PASS

from .base_stage import BaseStage
from .helpers import build_criteria


ROW_DELETE_LABELS = ("删除", "移除", "Delete", "删除数据")
BATCH_DELETE_LABELS = ("批量删除", "批删", "Batch Delete")


class DeleteStage(BaseStage):
    name = "delete"
    description = "Delete a record and verify removal"

    def _execute_impl(self) -> Dict[str, Any]:
        assert self.context is not None
        base_test = self.context.base_test
        capabilities = self.context.capabilities or {}

        if not (capabilities.get("delete") or capabilities.get("batch_delete")):
            raise ActionFailedError(
                "Delete capability missing",
                code="CAPABILITY_MISSING",
                context={"capabilities": capabilities},
                url=base_test.page.url,
            )

        row_index, criteria = self._pick_target_row()
        if row_index is None or not criteria:
            raise ActionFailedError(
                "No target row available for delete",
                code="NO_DATA",
                context={},
                url=base_test.page.url,
            )

        self.context.set_generated_data({"criteria": criteria})
        self._emit_action_executing("DELETE", criteria=criteria, row_index=row_index)

        deleted_by = self._delete_by_row_action(row_index)
        if not deleted_by and capabilities.get("batch_delete"):
            self._delete_by_batch(row_index)
            deleted_by = "batch_delete"

        if not deleted_by:
            raise ActionFailedError(
                "Delete action not found",
                code="DELETE_ACTION_NOT_FOUND",
                context={"row_index": row_index},
                url=base_test.page.url,
            )

        self._confirm_delete()
        self._wait_after_delete()

        base_test.table_utils.assert_row_not_exists(criteria, contains=True, limit=150)

        result = {
            "criteria": criteria,
            "row_index": row_index,
            "deleted_by": deleted_by,
            "summary": f"Deleted row index={row_index} via {deleted_by}",
        }
        self._emit_action_completed("DELETE", result=result, status=STATUS_PASS)
        return result

    def _pick_target_row(self) -> Tuple[Optional[int], Dict[str, str]]:
        assert self.context is not None
        base_test = self.context.base_test

        existing = self.context.generated_data.get("criteria")
        if isinstance(existing, dict) and existing:
            idx = base_test.table_utils.find_row(existing, contains=True, limit=120)
            if idx is not None:
                return idx, {str(k): str(v) for k, v in existing.items()}

        rows = base_test.table_utils.get_rows(limit=20)
        if not rows:
            return None, {}
        criteria, _ = build_criteria(rows[0])
        idx = base_test.table_utils.find_row(criteria, contains=True, limit=80)
        return idx, criteria

    def _delete_by_row_action(self, row_index: int) -> Optional[str]:
        assert self.context is not None
        base_test = self.context.base_test
        for label in ROW_DELETE_LABELS:
            try:
                base_test.table_utils.click_row_action(row_index, label)
                return label
            except Exception:
                continue
        return None

    def _delete_by_batch(self, row_index: int) -> None:
        assert self.context is not None
        base_test = self.context.base_test
        base_test.table_utils.select_row_checkbox(row_index)
        for label in BATCH_DELETE_LABELS:
            try:
                button = base_test.finder.button(label)
                if button.is_visible():
                    button.click()
                    return
            except Exception:
                continue
        raise ActionFailedError(
            "Batch delete button not found",
            code="BATCH_DELETE_BUTTON_NOT_FOUND",
            context={"row_index": row_index},
            url=base_test.page.url,
        )

    def _confirm_delete(self) -> None:
        assert self.context is not None
        base_test = self.context.base_test
        root = base_test.dialog_utils.current_root()
        try:
            if root is not None:
                base_test.dialog_utils.confirm(text="确定", root=root)
            else:
                base_test.dialog_utils.confirm(text="确定")
        except Exception:
            # some dialogs use different confirm text
            base_test.dialog_utils.confirm(text="确认")

    def _wait_after_delete(self) -> None:
        assert self.context is not None
        base_test = self.context.base_test
        try:
            base_test.notification.wait_success(keyword="成功", timeout_ms=4000)
        except Exception:
            pass
        try:
            base_test.waiter.refresh_complete(timeout_ms=20000)
        except Exception:
            try:
                base_test.waiter.loading_gone(timeout_ms=10000)
            except Exception:
                pass
