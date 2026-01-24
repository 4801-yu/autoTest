from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Tuple

from utils.helpers import ActionFailedError
from utils.ui.form_utils import ControlType, FieldMeta

from tests.smoke.events.event_handlers import STATUS_PASS

from .base_stage import BaseStage
from .helpers import build_criteria, now_token, pick_update_fields, to_field_items, value_for_field


ROW_EDIT_LABELS = ("编辑", "修改", "更新", "Edit", "Update")


class UpdateStage(BaseStage):
    name = "update"
    description = "Update an existing record"

    def _execute_impl(self) -> Dict[str, Any]:
        assert self.context is not None
        base_test = self.context.base_test
        capabilities = self.context.capabilities or {}

        if not (capabilities.get("update") or capabilities.get("edit")):
            raise ActionFailedError(
                "Update capability missing",
                code="CAPABILITY_MISSING",
                context={"capabilities": capabilities},
                url=base_test.page.url,
            )

        row_index, target_row, criteria = self._pick_target_row()
        if row_index is None or not target_row:
            raise ActionFailedError(
                "No target row available for update",
                code="NO_DATA",
                context={},
                url=base_test.page.url,
            )

        self._emit_action_executing("UPDATE", criteria=criteria, row_index=row_index)
        self._open_edit_dialog(row_index)

        dialog_root = base_test.dialog_utils.current_root()
        if dialog_root is None:
            raise ActionFailedError(
                "Dialog root not found after opening edit",
                code="DIALOG_NOT_FOUND",
                context={"row_index": row_index},
                url=base_test.page.url,
            )

        fields = base_test.form_utils.extract_fields(dialog_root)
        self._emit_fields_extracted("form", to_field_items(fields))

        changes = self._build_changes(dialog_root, fields)
        if not changes:
            raise ActionFailedError(
                "No changes generated for update",
                code="NO_CHANGES",
                context={"field_count": len(fields)},
                url=base_test.page.url,
            )

        self.context.set_generated_data({"update_changes": changes, "criteria": criteria})
        self._emit_data_generated(changes)

        ok, message = base_test.submit_dialog(wait_refresh=True)
        if not ok:
            raise ActionFailedError(
                f"Dialog submit failed: {message}",
                code="SUBMIT_FAILED",
                context={"message": message},
                url=base_test.page.url,
            )

        verify_index = base_test.table_utils.find_row(criteria, contains=True, limit=120)
        if verify_index is None:
            raise ActionFailedError(
                "Updated row not found",
                code="ROW_NOT_FOUND",
                context={"criteria": criteria},
                url=base_test.page.url,
            )

        base_test.table_utils.assert_row_values(verify_index, changes, contains=True)
        row_snapshot = base_test.table_utils.get_row(verify_index, limit=150)

        result = {
            "criteria": criteria,
            "row_index": verify_index,
            "target_row": target_row,
            "changes": changes,
            "row_snapshot": row_snapshot,
            "summary": f"Updated row index={verify_index}",
        }
        self.context.set_generated_data({"row_snapshot": row_snapshot})
        self._emit_action_completed("UPDATE", result=result, status=STATUS_PASS)
        return result

    def _pick_target_row(self) -> Tuple[Optional[int], Dict[str, Any], Dict[str, str]]:
        assert self.context is not None
        base_test = self.context.base_test
        query_rows = self.context.generated_data.get("query_rows") or []

        if query_rows:
            candidate = query_rows[0]
            criteria, _ = build_criteria(candidate)
            idx = base_test.table_utils.find_row(criteria, contains=True, limit=80)
            if idx is None:
                self.context.add_warning("Query sample row not found; falling back to first row")
            else:
                return idx, base_test.table_utils.get_row(idx, limit=80), criteria

        rows = base_test.table_utils.get_rows(limit=20)
        if not rows:
            return None, {}, {}
        criteria, _ = build_criteria(rows[0])
        return 0, rows[0], criteria

    def _open_edit_dialog(self, row_index: int) -> None:
        assert self.context is not None
        base_test = self.context.base_test
        last_error: Optional[Exception] = None

        for label in ROW_EDIT_LABELS:
            try:
                base_test.table_utils.click_row_action(row_index, label)
                return
            except Exception as exc:
                last_error = exc
                continue

        for label in ROW_EDIT_LABELS:
            try:
                button = base_test.finder.button(label)
                if button.is_visible():
                    button.click()
                    return
            except Exception as exc:
                last_error = exc
                continue

        raise ActionFailedError(
            "Edit action not found",
            code="EDIT_BUTTON_NOT_FOUND",
            context={"row_index": row_index, "error": str(last_error) if last_error else ""},
            url=base_test.page.url,
        )

    def _build_changes(self, dialog_root, fields: List[FieldMeta]) -> Dict[str, Any]:
        assert self.context is not None
        base_test = self.context.base_test
        token = now_token()
        selected = pick_update_fields(fields, limit=3)
        changes: Dict[str, Any] = {}

        for field in selected:
            label = field.label
            try:
                original = base_test.form_utils.get(dialog_root, label, strict=False)
            except Exception:
                original = ""

            new_value = self._new_value(field, original, token)
            try:
                actual = base_test.form_utils.fill(dialog_root, label, new_value, strict=False)
                changes[label] = actual
            except Exception as exc:
                self.context.add_warning("Failed to apply update change", context={"label": label, "error": str(exc)})

        return changes

    def _new_value(self, field: FieldMeta, original: Any, token: str) -> Any:
        ct = field.control_type
        if ct in (ControlType.SELECT, ControlType.DICT_SELECT, ControlType.TREE_SELECT, ControlType.REMOTE_SELECT):
            return "__AUTO_FIRST__"
        if ct in (ControlType.RADIO, ControlType.CHECKBOX):
            return "__AUTO_FIRST__"
        if ct == ControlType.NUMBER_INPUT:
            try:
                return int(original) + 1
            except Exception:
                return 1
        if ct == ControlType.DATE_PICKER:
            return value_for_field(field, seed=token)
        text = str(original or "").strip()
        suffix = f"_upd_{token[-6:]}"
        if text:
            return f"{text}{suffix}"
        return value_for_field(field, seed=token)
