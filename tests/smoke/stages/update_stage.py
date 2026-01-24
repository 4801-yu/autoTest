from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Dict, List, Sequence, Tuple
import re

from utils.helpers import ActionFailedError, AssertionFailedError
from utils.ui.form_utils import ControlType, FieldMeta

from ..events.event_handlers import build_error_payload
from .base_stage import BaseStage

_KEY_PATTERNS = ["编码", "名称", "单号", "编号", "code", "name", "id"]
_UNIQUE_LABEL_TOKENS = ["编码", "单号", "编号", "id", "code"]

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

_INTERACTIVE_SELECTOR = (
    "input:not([type='hidden']), textarea, .el-select, .ant-select, .el-cascader, "
    ".el-tree-select, .ant-tree-select, .el-switch, .ant-switch, [role='switch'], "
    "[role='checkbox'], [role='radio'], input[type='checkbox'], input[type='radio'], "
    ".el-radio, .ant-radio-wrapper, .el-checkbox, .ant-checkbox-wrapper"
)


def _ts() -> str:
    return datetime.now().strftime("%H%M%S")


def _normalize_value(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, (list, tuple, set)):
        return ",".join(_normalize_value(item) for item in value)
    text = " ".join(str(value).split()).strip()
    text = re.sub(r"[/.]", "-", text)
    text = text.replace("年", "-").replace("月", "-").replace("日", "")
    return text.strip()


def _normalize_map(data: Dict[str, Any]) -> Dict[str, str]:
    return {k: _normalize_value(v) for k, v in (data or {}).items()}


def _is_non_empty_row(row: Dict[str, Any]) -> bool:
    return any(_normalize_value(v) for v in (row or {}).values())


def _is_unique_label(label: str) -> bool:
    lower = (label or "").lower()
    return any(token.lower() in lower for token in _UNIQUE_LABEL_TOKENS)


def _primary_keys_from_criteria(criteria: Dict[str, str]) -> List[Dict[str, str]]:
    keys: List[Dict[str, str]] = []
    for key, value in (criteria or {}).items():
        norm = _normalize_value(value)
        if not norm:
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
        editable_fields = self._filter_editable_fields(dialog_root, fields)
        if not editable_fields:
            raise ActionFailedError(
                "未找到可编辑字段",
                code="UPDATE_NO_EDITABLE_FIELDS",
                url=self.context.base_test.page.url,
            )

        self._emit_fields_extracted("form_editable", [self._field_brief(field) for field, _ in editable_fields])

        old_values = self._read_values(dialog_root, editable_fields)
        new_values = self._fill_all_fields(dialog_root, editable_fields, old_values)

        payload = {"update_old_values": old_values, "update_changes": new_values}
        self._emit_data_generated(payload)
        self.context.set_generated_data(payload)
        self.context.verification_data.update({"criteria": criteria, "expected_changes": new_values})

        ok, message = self.context.base_test.submit_dialog(wait_refresh=True)
        if not ok:
            raise AssertionError(f"提交失败: {message}")

        self._wait_after_submit()

        reopen_index, cur_values = self._reopen_and_read(criteria, editable_fields)
        verify = self._verify_all_changed(old_values, new_values, cur_values)

        primary_keys = _primary_keys_from_criteria(criteria)
        result = {
            "summary": "Update succeeded",
            "criteria": criteria,
            "old_values": old_values,
            "new_values": new_values,
            "primary_keys": primary_keys,
            "row_index": reopen_index,
            "verify": verify,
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
        button_locator = page.locator(
            "button:visible, .el-button:visible, .ant-btn:visible, a:visible, [role='button']:visible"
        )
        texts = button_locator.all_text_contents() if button_locator.count() > 0 else []
        normalized = ["".join((t or "").split()) for t in texts]
        if any("编辑" in text for text in normalized):
            return True
        return page.locator("[aria-label*='编辑']:visible, [title*='编辑']:visible").count() > 0

    def _create_criteria(self) -> Dict[str, str]:
        create_result = self.context.stage_results.get("create", {}).get("result", {})
        criteria = create_result.get("criteria") if isinstance(create_result, dict) else None
        return {k: str(v) for k, v in (criteria or {}).items() if v not in (None, "")}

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

    # ---------------- editable fields ----------------
    def _filter_editable_fields(self, dialog_root, fields: Sequence[FieldMeta]) -> List[Tuple[FieldMeta, Any]]:
        form_utils = self.context.base_test.form_utils
        editable: List[Tuple[FieldMeta, Any]] = []
        skipped: List[Dict[str, Any]] = []

        for field in fields:
            if field.disabled or field.control_type == ControlType.UPLOAD:
                skipped.append({"label": field.label, "reason": "disabled_or_upload"})
                continue
            if _is_unique_label(field.label):
                skipped.append({"label": field.label, "reason": "unique_key"})
                continue
            try:
                content = form_utils._locate_content(dialog_root, field.label, strict=False)
            except Exception as exc:  # noqa: BLE001 - 定位失败直接跳过
                payload = build_error_payload(exc, default_code="FIELD_LOCATE_FAILED")
                skipped.append({"label": field.label, "reason": "locate_failed", "error": payload})
                continue
            if self._is_readonly(content):
                skipped.append({"label": field.label, "reason": "readonly"})
                continue
            if self._is_display_only(content):
                skipped.append({"label": field.label, "reason": "display_only"})
                continue
            editable.append((field, content))

        if skipped:
            self.context.add_warning("部分字段被跳过（不可编辑或纯展示）", {"skipped": skipped[:10], "count": len(skipped)})
        return editable

    def _is_readonly(self, content) -> bool:
        readonly_tokens = ["readonly", "is-readonly", "ant-input-disabled"]
        try:
            class_name = (content.get_attribute("class") or "").lower()
        except Exception:
            class_name = ""
        if any(token in class_name for token in readonly_tokens):
            return True
        if content.locator("[readonly], [aria-readonly='true'], [data-readonly='true']").count() > 0:
            return True
        if content.locator("input[readonly], textarea[readonly]").count() > 0:
            return True
        return False

    def _is_display_only(self, content) -> bool:
        try:
            return content.locator(_INTERACTIVE_SELECTOR).count() == 0
        except Exception:
            return False

    # ---------------- read & fill ----------------
    def _read_values(self, dialog_root, editable_fields: Sequence[Tuple[FieldMeta, Any]]) -> Dict[str, str]:
        form_utils = self.context.base_test.form_utils
        values: Dict[str, str] = {}
        for field, _ in editable_fields:
            try:
                raw = form_utils.get(dialog_root, field.label, strict=False)
            except Exception as exc:  # noqa: BLE001
                payload = build_error_payload(exc, default_code="UPDATE_GET_FAILED")
                raise ActionFailedError(
                    "读取字段值失败",
                    code="UPDATE_GET_FAILED",
                    context={"label": field.label, "error": payload},
                    url=self.context.base_test.page.url,
                ) from exc
            values[field.label] = _normalize_value(raw)
        return values

    def _fill_all_fields(
        self,
        dialog_root,
        editable_fields: Sequence[Tuple[FieldMeta, Any]],
        old_values: Dict[str, str],
    ) -> Dict[str, str]:
        form_utils = self.context.base_test.form_utils
        new_values: Dict[str, str] = {}

        for field, _ in editable_fields:
            label = field.label
            old_norm = old_values.get(label, "")
            desired = self._next_value(field, old_norm, attempt=1)
            actual = self._fill_and_readback(dialog_root, label, desired, old_norm)
            if actual == old_norm:
                desired_retry = self._next_value(field, old_norm, attempt=2)
                actual = self._fill_and_readback(dialog_root, label, desired_retry, old_norm)
            new_values[label] = actual

        return new_values

    def _fill_and_readback(self, dialog_root, label: str, value: Any, old_norm: str) -> str:
        form_utils = self.context.base_test.form_utils
        try:
            form_utils.fill(dialog_root, label, value, strict=False)
            current = form_utils.get(dialog_root, label, strict=False)
        except Exception as exc:  # noqa: BLE001
            payload = build_error_payload(exc, default_code="UPDATE_FILL_FAILED")
            raise ActionFailedError(
                "编辑字段填充失败",
                code="UPDATE_FILL_FAILED",
                context={"label": label, "value": value, "error": payload},
                url=self.context.base_test.page.url,
            ) from exc
        current_norm = _normalize_value(current)
        if current_norm == old_norm:
            # 记录一次 warning，最终断言会给出完整上下文。
            self.context.add_warning(
                "字段填充后值未变化",
                {"label": label, "value": value, "old": old_norm, "current": current_norm},
            )
        return current_norm

    def _next_value(self, field: FieldMeta, old_norm: str, *, attempt: int) -> Any:
        if field.control_type in _INPUT_TYPES:
            base = old_norm or "upd"
            suffix = f"_upd_{_ts()}" if attempt == 1 else f"_upd_{_ts()}_{attempt}"
            candidate = f"{base}{suffix}"[:100]
            if _normalize_value(candidate) == old_norm:
                candidate = f"{candidate}_x"
            return candidate
        if field.control_type in _SELECT_TYPES:
            return "__AUTO_NEXT__"
        if field.control_type in _DATE_TYPES:
            return self._next_date(old_norm, attempt)
        if field.control_type in _NUMBER_TYPES:
            return self._next_number(old_norm, attempt)
        if field.control_type in _SWITCH_TYPES:
            return not self._to_bool(old_norm)
        if field.control_type in _RADIO_CHECK_TYPES:
            return "__AUTO_NEXT__"
        return f"upd_{_ts()}_{attempt}"

    def _next_date(self, old_norm: str, attempt: int) -> str:
        base_day = datetime.now().date() + timedelta(days=attempt)
        candidate = base_day.strftime("%Y-%m-%d")
        if candidate == old_norm:
            candidate = (base_day + timedelta(days=1)).strftime("%Y-%m-%d")
        return candidate

    def _next_number(self, old_norm: str, attempt: int) -> int | float:
        try:
            value = float(old_norm)
        except Exception:
            return attempt
        new_value = value + attempt
        if new_value.is_integer():
            return int(new_value)
        return new_value

    def _to_bool(self, value: Any) -> bool:
        text = _normalize_value(value).lower()
        if text in {"true", "1", "是", "启用", "开", "on"}:
            return True
        if text in {"false", "0", "否", "停用", "关", "off"}:
            return False
        return bool(text)

    # ---------------- reopen & verify ----------------
    def _wait_after_submit(self) -> None:
        waiter = self.context.base_test.waiter
        try:
            waiter.refresh_complete(timeout_ms=15000)
        except Exception:
            pass
        try:
            waiter.loading_gone(timeout_ms=8000)
        except Exception:
            pass

    def _reopen_and_read(
        self,
        criteria: Dict[str, str],
        editable_fields: Sequence[Tuple[FieldMeta, Any]],
    ) -> Tuple[int, Dict[str, str]]:
        table = self.context.base_test.table_utils
        row_match = table.find_row(criteria, contains=True, limit=50, timeout_ms=10000)
        if row_match is None:
            raise AssertionFailedError(
                "保存后未找到目标行",
                code="UPDATE_ROW_NOT_FOUND",
                context={"criteria": criteria},
                url=self.context.base_test.page.url,
            )
        row_index, _ = row_match

        self._emit_action_executing(
            "UPDATE",
            summary="Reopen edit dialog for verification",
            criteria=criteria,
            row_index=row_index,
        )
        self._open_edit_dialog(row_index)

        dialog_root = self.context.base_test.dialog_utils.current_root()
        if dialog_root is None:
            raise ActionFailedError("未找到编辑弹窗", code="DIALOG_NOT_FOUND", url=self.context.base_test.page.url)

        cur_values = self._read_values(dialog_root, editable_fields)
        return row_index, cur_values

    def _verify_all_changed(
        self,
        old_values: Dict[str, str],
        new_values: Dict[str, str],
        cur_values: Dict[str, str],
    ) -> Dict[str, Any]:
        old_norm = _normalize_map(old_values)
        cur_norm = _normalize_map(cur_values)

        unchanged_labels = [label for label, old_val in old_norm.items() if cur_norm.get(label, "") == old_val]
        changed_count = len(old_norm) - len(unchanged_labels)
        verify = {
            "total": len(old_norm),
            "changed": changed_count,
            "unchanged": len(unchanged_labels),
            "method": "reopen_edit_dialog",
        }

        if unchanged_labels:
            context = {
                "unchanged_labels": unchanged_labels[:10],
                "old_values": {k: old_norm.get(k, "") for k in unchanged_labels[:10]},
                "cur_values": {k: cur_norm.get(k, "") for k in unchanged_labels[:10]},
                "new_values": {k: new_values.get(k, "") for k in unchanged_labels[:10]},
                "verify": verify,
            }
            err = AssertionError(f"存在未变化字段: {context}")
            setattr(err, "context", context)
            raise err

        return verify

    # ---------------- criteria helpers ----------------
    def _build_criteria_from_row(self, row: Dict[str, Any]) -> Dict[str, str]:
        unique_first = self._criteria_by_tokens(row, _UNIQUE_LABEL_TOKENS)
        if unique_first:
            return unique_first
        pattern_match = self._criteria_by_tokens(row, _KEY_PATTERNS)
        if pattern_match:
            return pattern_match
        for key, value in (row or {}).items():
            if value not in (None, ""):
                return {key: str(value)}
        first_key = next(iter(row))
        return {first_key: str(row[first_key])}

    def _criteria_by_tokens(self, row: Dict[str, Any], tokens: Sequence[str]) -> Dict[str, str]:
        for key, value in (row or {}).items():
            if value in (None, ""):
                continue
            lower_key = (key or "").lower()
            if any(token.lower() in lower_key for token in tokens):
                return {key: str(value)}
        return {}

    @staticmethod
    def _field_brief(field: FieldMeta) -> Dict[str, Any]:
        return {
            "label": field.label,
            "control_type": field.control_type.value,
            "required": field.required,
            "disabled": field.disabled,
        }


__all__ = ["UpdateStage"]
