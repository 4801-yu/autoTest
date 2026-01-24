from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List, Sequence, Tuple

from utils.helpers import ActionFailedError, AssertionFailedError
from utils.ui.asserts.table_asserts import normalize_table_value
from utils.ui.form_utils import ControlType, FieldMeta

from ..events.event_handlers import build_error_payload
from .base_stage import BaseStage

_KEY_PATTERNS = ["编码", "名称", "单号", "编号", "code", "name", "id"]
_FORBIDDEN_LABEL_TOKENS = ["编码", "单号", "编号", "code", "id"]

_SELECT_TYPES = {
    ControlType.SELECT,
    ControlType.DICT_SELECT,
    ControlType.TREE_SELECT,
    ControlType.REMOTE_SELECT,
}
_INPUT_TYPES = {ControlType.INPUT, ControlType.JSON_INPUT}
_NUMBER_TYPES = {ControlType.NUMBER_INPUT}
_DATE_TYPES = {ControlType.DATE_PICKER}
_SWITCH_TYPES = {ControlType.SWITCH}
_RADIO_CHECK_TYPES = {ControlType.RADIO, ControlType.CHECKBOX}

_PREFERRED_TYPES = _INPUT_TYPES | _SELECT_TYPES | _NUMBER_TYPES | _DATE_TYPES


def _ts() -> str:
    return datetime.now().strftime("%H%M%S")


def _today_plus_one() -> str:
    return (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")


def _normalize_criteria(criteria: Dict[str, Any]) -> Dict[str, str]:
    return {k: str(v) for k, v in (criteria or {}).items() if v not in (None, "")}


def _is_non_empty_row(row: Dict[str, Any]) -> bool:
    return any(normalize_table_value(v) for v in (row or {}).values())


def _matches_pattern(label: str) -> bool:
    lower = (label or "").lower()
    return any(token.lower() in lower for token in _KEY_PATTERNS)


def _is_forbidden_label(label: str) -> bool:
    lower = (label or "").lower()
    return any(token.lower() in lower for token in _FORBIDDEN_LABEL_TOKENS)


def _coerce_bool(value: Any) -> bool:
    if isinstance(value, bool):
        return value
    text = normalize_table_value(value).lower()
    if text in {"true", "1", "是", "启用", "开", "on"}:
        return True
    if text in {"false", "0", "否", "停用", "关", "off"}:
        return False
    return bool(text)


def _primary_keys_from_criteria(criteria: Dict[str, str]) -> List[Dict[str, str]]:
    keys: List[Dict[str, str]] = []
    for key, value in (criteria or {}).items():
        if not normalize_table_value(value):
            continue
        keys.append({"key": key, "value": str(value)})
        if len(keys) >= 3:
            break
    return keys[:3]


class UpdateStage(BaseStage):
    def __init__(self) -> None:
        super().__init__(name="update", description="Update an existing record")

    def _execute_impl(self) -> Dict[str, Any]:
        if not self._has_update_capability():
            raise ActionFailedError(
                "页面不支持编辑",
                code="CAPABILITY_MISSING",
                context={"action": "UPDATE"},
                url=self.context.base_test.page.url,
            )

        row_index, target_row, criteria, used_create_criteria = self._select_target_row()
        create_criteria = self._create_criteria()

        self._emit_action_executing(
            "UPDATE",
            summary="Open edit dialog",
            criteria=criteria,
            row_index=row_index,
            used_create_criteria=used_create_criteria,
        )
        self._open_edit_dialog(row_index)

        dialog_root = self.context.base_test.dialog_utils.current_root()
        if dialog_root is None:
            raise ActionFailedError("未找到编辑弹窗", code="DIALOG_NOT_FOUND", url=self.context.base_test.page.url)

        fields = self.context.base_test.form_utils.extract_fields(dialog_root)
        changes = self._build_changes(dialog_root, fields)
        changes_map = changes["changes_map"]

        self.context.set_generated_data({"update_changes": changes_map})
        self._emit_data_generated(changes_map)
        self.context.verification_data.update({"criteria": criteria, "expected_changes": changes_map})

        ok, message = self.context.base_test.submit_dialog(wait_refresh=True)
        if not ok:
            raise AssertionError(f"提交失败: {message}")

        verify_criteria = create_criteria or criteria
        verified_index, row_snapshot = self._verify_row(verify_criteria, changes_map)

        primary_keys = _primary_keys_from_criteria(verify_criteria)
        result = {
            "summary": "Update succeeded",
            "criteria": verify_criteria,
            "changes_map": changes_map,
            "primary_keys": primary_keys,
            "row_index": verified_index,
            "row_snapshot": row_snapshot,
            "target_row": target_row,
        }
        self._emit_action_completed("UPDATE", result, status="PASSED")
        return result

    # ---------------- capability & selection ----------------
    def _has_update_capability(self) -> bool:
        capabilities = self.context.capabilities or {}
        if capabilities.get("update") or capabilities.get("edit"):
            return True

        page = self.context.base_test.page
        button_locator = page.locator("button:visible, .el-button:visible, .ant-btn:visible, a:visible, [role='button']:visible")
        texts = button_locator.all_text_contents() if button_locator.count() > 0 else []
        normalized = ["".join((t or "").split()) for t in texts]
        if any("编辑" in text for text in normalized):
            return True
        return page.locator("[aria-label*='编辑']:visible, [title*='编辑']:visible").count() > 0

    def _create_criteria(self) -> Dict[str, str]:
        create_result = self.context.stage_results.get("create", {}).get("result", {})
        criteria = create_result.get("criteria") if isinstance(create_result, dict) else None
        return _normalize_criteria(criteria or {})

    def _select_target_row(self) -> Tuple[int, Dict[str, Any], Dict[str, str], bool]:
        table = self.context.base_test.table_utils
        create_criteria = self._create_criteria()
        if create_criteria:
            row_match = table.find_row(create_criteria, contains=True, limit=50, timeout_ms=8000)
            if row_match is not None:
                row_index, row_dict = row_match
                return row_index, row_dict, create_criteria, True

        rows = table.get_rows(limit=20)
        if not rows:
            raise ActionFailedError(
                "表格无数据，无法编辑",
                code="TABLE_NO_DATA_FOR_UPDATE",
                url=self.context.base_test.page.url,
            )

        for idx, row in enumerate(rows):
            if _is_non_empty_row(row):
                criteria = self._build_criteria_from_row(row)
                return idx, row, criteria, False

        raise ActionFailedError(
            "表格无有效数据，无法编辑",
            code="TABLE_NO_DATA_FOR_UPDATE",
            context={"rows_checked": len(rows)},
            url=self.context.base_test.page.url,
        )

    # ---------------- open dialog ----------------
    def _open_edit_dialog(self, row_index: int) -> None:
        table = self.context.base_test.table_utils
        last_error: Exception | None = None

        if hasattr(table, "click_row_action"):
            try:
                table.click_row_action(row_index, "编辑")
                self.context.base_test.waiter.dialog_ready(timeout_ms=10000)
                return
            except Exception as exc:  # noqa: BLE001 - 需要 fallback
                last_error = exc

        row = self._row_locator(row_index)
        if row is None or row.count() == 0:
            raise ActionFailedError(
                "未找到目标行，无法点击编辑",
                code="TABLE_ROW_NOT_FOUND",
                context={"row_index": row_index},
                url=self.context.base_test.page.url,
            )

        selectors = [
            "xpath=.//*[self::button or self::a or self::span][normalize-space()='编辑' or .//span[normalize-space()='编辑']]",
            "xpath=.//*[self::button or self::a or self::span][contains(normalize-space(),'编辑') or .//span[contains(normalize-space(),'编辑')]]",
            "[aria-label*='编辑'], [title*='编辑']",
        ]
        for selector in selectors:
            candidates = row.locator(selector)
            if candidates.count() == 0:
                continue
            try:
                candidates.first.click(timeout=3000)
                self.context.base_test.waiter.dialog_ready(timeout_ms=10000)
                return
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                continue

        raise ActionFailedError(
            "未找到编辑入口",
            code="UPDATE_BUTTON_NOT_FOUND",
            context={"row_index": row_index, "error": str(last_error) if last_error else ""},
            url=self.context.base_test.page.url,
        )

    def _row_locator(self, row_index: int):
        table = self.context.base_test.table_utils
        body_rows = getattr(table, "_body_rows", None)
        if callable(body_rows):
            return body_rows().nth(row_index)
        return self.context.base_test.page.locator("table tbody tr").nth(row_index)

    # ---------------- changes ----------------
    def _build_changes(self, dialog_root, fields: Sequence[FieldMeta]) -> Dict[str, Any]:
        editable = [
            field
            for field in fields
            if not field.disabled and field.control_type != ControlType.UPLOAD and not _is_forbidden_label(field.label)
        ]
        if not editable:
            raise ActionFailedError(
                "未找到可编辑字段",
                code="UPDATE_NO_EDITABLE_FIELDS",
                url=self.context.base_test.page.url,
            )

        editable.sort(key=self._field_priority)
        pick_count = min(3, max(1, len(editable)))
        selected = editable[:pick_count]

        changes_map: Dict[str, Any] = {}
        changed_fields: List[Dict[str, Any]] = []

        for field in selected:
            old_value = None
            try:
                old_value = self.context.base_test.form_utils.get(dialog_root, field.label, strict=False)
            except Exception:
                old_value = None

            desired_value = self._next_value(field, old_value)

            try:
                actual_value = self.context.base_test.form_utils.fill(dialog_root, field.label, desired_value, strict=False)
            except Exception as exc:  # noqa: BLE001 - select 允许降级
                if field.control_type in _SELECT_TYPES and desired_value == "__AUTO_NEXT__":
                    try:
                        actual_value = self.context.base_test.form_utils.fill(dialog_root, field.label, "__AUTO_FIRST__", strict=False)
                    except Exception as exc_retry:  # noqa: BLE001
                        payload = build_error_payload(exc_retry, default_code="UPDATE_FILL_FAILED")
                        self.context.add_warning("编辑字段填充失败，已跳过", {"field": field.label, "error": payload})
                        continue
                else:
                    payload = build_error_payload(exc, default_code="UPDATE_FILL_FAILED")
                    self.context.add_warning("编辑字段填充失败，已跳过", {"field": field.label, "error": payload})
                    continue

            changes_map[field.label] = actual_value
            changed_fields.append(
                {
                    "label": field.label,
                    "old": old_value,
                    "new": actual_value,
                    "control_type": field.control_type.value,
                }
            )

        if not changes_map:
            raise ActionFailedError(
                "未生成任何变更字段",
                code="UPDATE_NO_CHANGES",
                url=self.context.base_test.page.url,
            )

        return {"changed_fields": changed_fields, "changes_map": changes_map}

    def _field_priority(self, field: FieldMeta) -> Tuple[int, int, str]:
        required_rank = 0 if field.required else 1
        control_rank = 0 if field.control_type in _PREFERRED_TYPES else 1
        return required_rank, control_rank, field.label

    def _next_value(self, field: FieldMeta, old_value: Any) -> Any:
        if field.control_type in _INPUT_TYPES:
            base = normalize_table_value(old_value) or "upd"
            return f"{base}_upd_{_ts()}"[:80]
        if field.control_type in _SELECT_TYPES:
            return "__AUTO_NEXT__"
        if field.control_type in _DATE_TYPES:
            return _today_plus_one()
        if field.control_type in _NUMBER_TYPES:
            return self._increment_number(old_value)
        if field.control_type in _SWITCH_TYPES:
            return not _coerce_bool(old_value)
        if field.control_type in _RADIO_CHECK_TYPES:
            return "__AUTO_FIRST__"
        return f"upd_{_ts()}"

    def _increment_number(self, old_value: Any) -> int | float:
        if isinstance(old_value, (int, float)):
            return old_value + 1
        text = normalize_table_value(old_value)
        try:
            value = float(text)
        except Exception:
            return 1
        if value.is_integer():
            return int(value) + 1
        return value + 1

    # ---------------- verification ----------------
    def _verify_row(self, criteria: Dict[str, str], changes_map: Dict[str, Any]) -> Tuple[int, Dict[str, Any]]:
        table = self.context.base_test.table_utils
        row_match = table.find_row(criteria, contains=True, limit=50, timeout_ms=10000)
        if row_match is None:
            raise AssertionFailedError(
                "编辑后未找到目标行",
                code="UPDATE_ROW_NOT_FOUND",
                context={"criteria": criteria},
                url=self.context.base_test.page.url,
            )

        row_index, row_snapshot = row_match
        rows = table.get_rows(limit=row_index + 1)
        if row_index < len(rows):
            row_snapshot = rows[row_index]

        mismatches: Dict[str, Dict[str, str]] = {}
        for key, expected in changes_map.items():
            exp = normalize_table_value(expected)
            act = normalize_table_value(row_snapshot.get(key, ""))
            if exp and exp not in act:
                mismatches[key] = {"expected_contains": exp, "actual": act}

        if mismatches:
            raise AssertionFailedError(
                "编辑结果校验失败",
                code="UPDATE_VERIFY_FAILED",
                context={"criteria": criteria, "mismatches": mismatches, "row": row_snapshot},
                url=self.context.base_test.page.url,
            )

        return row_index, row_snapshot

    def _build_criteria_from_row(self, row: Dict[str, Any]) -> Dict[str, str]:
        for key, value in (row or {}).items():
            if value in (None, ""):
                continue
            if _matches_pattern(key):
                return {key: str(value)}
        for key, value in (row or {}).items():
            if value not in (None, ""):
                return {key: str(value)}
        first_key = next(iter(row))
        return {first_key: str(row[first_key])}


__all__ = ["UpdateStage"]
