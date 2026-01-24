from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Sequence, Tuple
import re

from utils.helpers import ActionFailedError, AssertionFailedError
from utils.ui.form_utils import ControlType, FieldMeta
from utils.ui.asserts.table_asserts import normalize_table_value

from ..events.event_handlers import build_error_payload
from .base_stage import BaseStage


_KEY_PATTERNS = ["编码", "名称", "单号", "编号", "code", "name", "id"]
_UNIQUE_TOKENS = ["编码", "编号", "code", "id", "ID", "单号"]
_INPUT_TYPES = {ControlType.INPUT, ControlType.JSON_INPUT}
_SELECT_TYPES = {
    ControlType.SELECT,
    ControlType.DICT_SELECT,
    ControlType.TREE_SELECT,
    ControlType.REMOTE_SELECT,
    ControlType.RADIO,
    ControlType.CHECKBOX,
}


def _ts() -> str:
    return datetime.now().strftime("%H%M%S")


class UpdateStage(BaseStage):
    def __init__(self) -> None:
        super().__init__(name="update", description="Update an existing record")

    def _execute_impl(self) -> Dict[str, Any]:
        capabilities = self.context.capabilities
        if not (capabilities.get("update") or capabilities.get("edit")):
            raise ActionFailedError(
                "页面不支持编辑",
                code="CAPABILITY_MISSING",
                context={"capabilities": capabilities},
                url=self.context.base_test.page.url,
            )

        rows = self._select_rows()
        target_row = rows[0]
        row_index = 0
        criteria = self._build_criteria_from_row(target_row)

        self._emit_action_executing("UPDATE", summary="Open edit dialog", criteria=criteria)
        self._open_edit_dialog(row_index)

        dialog_root = self.context.base_test.dialog_utils.current_root()
        if dialog_root is None:
            raise ActionFailedError("未找到编辑弹窗", code="DIALOG_NOT_FOUND", url=self.context.base_test.page.url)

        fields = self.context.base_test.form_utils.extract_fields(dialog_root)
        changes = self._build_changes(dialog_root, fields, criteria)
        if not changes:
            raise ActionFailedError(
                "未生成任何变更字段",
                code="UPDATE_NO_CHANGES",
                context={"criteria": criteria},
                url=self.context.base_test.page.url,
            )

        self._emit_data_generated(changes)
        self.context.set_generated_data({"update_changes": changes})
        self.context.verification_data.update({"criteria": criteria, "expected_changes": changes})

        ok, message = self.context.base_test.submit_dialog(wait_refresh=True)
        if not ok:
            raise ActionFailedError(
                "提交编辑失败",
                code="UPDATE_SUBMIT_FAILED",
                context={"message": message},
                url=self.context.base_test.page.url,
            )

        verified_index, row_snapshot = self._verify_row(criteria, changes)
        result = {
            "summary": "Update succeeded",
            "criteria": criteria,
            "changes": changes,
            "row_index": verified_index,
            "row_snapshot": row_snapshot,
            "target_row": target_row,
        }
        self._emit_action_completed("UPDATE", result, status="PASSED")
        return result

    def _select_rows(self) -> List[Dict[str, Any]]:
        query_result = self.context.stage_results.get("query", {}).get("result", {})
        rows = query_result.get("rows") if isinstance(query_result, dict) else None
        if not rows:
            rows = self.context.base_test.table_utils.get_rows(limit=20)
        if not rows:
            raise ActionFailedError(
                "表格无数据，无法编辑",
                code="UPDATE_NO_DATA",
                url=self.context.base_test.page.url,
            )
        return rows

    def _open_edit_dialog(self, row_index: int) -> None:
        table = self.context.base_test.table_utils
        try:
            table.click_row_action(row_index, "编辑")
            return
        except Exception:
            pass

        aliases = ["编辑", "修改", "更新"]
        finder = self.context.base_test.finder
        last_error: Exception | None = None
        for alias in aliases:
            try:
                finder.button(alias).click()
                return
            except Exception as exc:  # noqa: BLE001 - 尝试多个候选
                last_error = exc
                continue
        raise ActionFailedError(
            "未找到编辑入口",
            code="UPDATE_BUTTON_NOT_FOUND",
            context={"aliases": aliases, "error": str(last_error) if last_error else ""},
            url=self.context.base_test.page.url,
        )

    def _build_changes(self, dialog_root, fields: Sequence[FieldMeta], criteria: Dict[str, str]) -> Dict[str, Any]:
        editable = [f for f in fields if not f.disabled and f.control_type != ControlType.UPLOAD]
        editable = [f for f in editable if not self._is_unique_field(f.label, criteria)]
        editable.sort(key=lambda f: (not f.required, f.label))
        selected = editable[:3]

        changes: Dict[str, Any] = {}
        for field in selected:
            try:
                current = self.context.base_test.form_utils.get(dialog_root, field.label, strict=False)
            except Exception:
                current = ""

            new_value = self._updated_value(field, current)
            try:
                actual = self.context.base_test.form_utils.fill(dialog_root, field.label, new_value, strict=False)
                changes[field.label] = actual
            except Exception as exc:  # noqa: BLE001 - 跳过难填字段但记录 warning
                payload = build_error_payload(exc, default_code="UPDATE_FILL_FAILED")
                self.context.add_warning("编辑字段填充失败，已跳过", {"field": field.label, "error": payload})
                continue

        return changes

    def _verify_row(self, criteria: Dict[str, str], changes: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        table = self.context.base_test.table_utils
        row_index = table.find_row(criteria)
        if row_index is None:
            row_index = table.find_row(criteria, contains=True, limit=50)
        if row_index is None:
            raise AssertionFailedError(
                "编辑后未找到目标行",
                code="UPDATE_ROW_NOT_FOUND",
                context={"criteria": criteria},
                url=self.context.base_test.page.url,
            )

        rows = table.get_rows(limit=row_index + 1)
        row_snapshot = rows[row_index] if row_index < len(rows) else {}

        mismatches: Dict[str, Dict[str, str]] = {}
        for key, expected in changes.items():
            exp = normalize_table_value(expected)
            act = normalize_table_value(row_snapshot.get(key, ""))
            if exp and exp not in act:
                mismatches[key] = {"expected_contains": exp, "actual": act}

        if mismatches:
            raise AssertionFailedError(
                "编辑结果校验失败",
                code="UPDATE_VERIFY_FAILED",
                context={"criteria": criteria, "mismatches": mismatches},
                url=self.context.base_test.page.url,
            )

        return row_index, row_snapshot

    def _build_criteria_from_row(self, row: Dict[str, Any]) -> Dict[str, str]:
        for key, value in row.items():
            if value in (None, ""):
                continue
            if any(pat.lower() in key.lower() for pat in _KEY_PATTERNS):
                return {key: str(value)}
        first_key = next(iter(row))
        return {first_key: str(row[first_key])}

    def _updated_value(self, field: FieldMeta, current: Any) -> Any:
        if field.control_type in _INPUT_TYPES:
            base = normalize_table_value(current) or field.label
            return f"{base}_upd_{_ts()}"[:60]
        if field.control_type in _SELECT_TYPES:
            return "__AUTO_FIRST__"
        if field.control_type == ControlType.NUMBER_INPUT:
            try:
                return int(current) + 1
            except Exception:
                return 1
        if field.control_type == ControlType.DATE_PICKER:
            return datetime.now().strftime("%Y-%m-%d")
        if field.control_type == ControlType.SWITCH:
            return not bool(current)
        return f"auto_upd_{_ts()}"

    def _is_unique_field(self, label: str, criteria: Dict[str, str]) -> bool:
        if label in criteria:
            return True
        return any(token.lower() in (label or "").lower() for token in _UNIQUE_TOKENS)


__all__ = ["UpdateStage"]
