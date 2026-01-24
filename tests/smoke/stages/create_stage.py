from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, Iterable, List, Sequence, Tuple
import random
import re

from utils.helpers import ActionFailedError, AssertionFailedError
from utils.ui.form_utils import ControlType, FieldMeta

from ..events.event_handlers import build_error_payload
from .base_stage import BaseStage


_KEY_PATTERNS = ["编码", "名称", "单号", "编号", "code", "name"]
_SELECT_TYPES = {
    ControlType.SELECT,
    ControlType.DICT_SELECT,
    ControlType.TREE_SELECT,
    ControlType.REMOTE_SELECT,
    ControlType.RADIO,
    ControlType.CHECKBOX,
}
_INPUT_TYPES = {ControlType.INPUT, ControlType.JSON_INPUT}


def _ts() -> str:
    return datetime.now().strftime("%H%M%S")


def _now_date() -> str:
    return datetime.now().strftime("%Y-%m-%d")


class CreateStage(BaseStage):
    def __init__(self) -> None:
        super().__init__(name="create", description="Create a new record")

    def _execute_impl(self) -> Dict[str, Any]:
        if not self.context.capabilities.get("create"):
            raise ActionFailedError(
                "页面不支持新增",
                code="CAPABILITY_MISSING",
                context={"capabilities": self.context.capabilities},
                url=self.context.base_test.page.url,
            )

        self._emit_action_executing("CREATE", summary="Open create dialog")
        self._click_create_button()

        dialog_root = self.context.base_test.dialog_utils.current_root()
        if dialog_root is None:
            raise ActionFailedError("未找到新增弹窗", code="DIALOG_NOT_FOUND", url=self.context.base_test.page.url)

        fields = self.context.base_test.form_utils.extract_fields(dialog_root)
        self._emit_fields_extracted("form", [self._field_brief(f) for f in fields])

        filled_data = self._fill_fields(dialog_root, fields)
        if not filled_data:
            raise ActionFailedError("无法生成表单数据", code="FORM_FILL_EMPTY", url=self.context.base_test.page.url)

        self._emit_data_generated(filled_data)
        self.context.set_generated_data({"create_filled": filled_data})

        ok, message = self.context.base_test.submit_dialog(wait_refresh=True)
        if not ok:
            raise ActionFailedError(
                "提交新增失败",
                code="CREATE_SUBMIT_FAILED",
                context={"message": message},
                url=self.context.base_test.page.url,
            )

        criteria = self._build_criteria(filled_data)
        row_index, row_snapshot = self._find_created_row(criteria)
        if row_index is None:
            raise AssertionFailedError(
                "新增后未找到目标行",
                code="CREATE_ROW_NOT_FOUND",
                context={"criteria": criteria},
                url=self.context.base_test.page.url,
            )

        primary_keys = self._primary_keys_from_data(filled_data, criteria)
        self.context.verification_data.update({"criteria": criteria, "primary_keys": primary_keys})
        self.context.set_generated_data({"primary_keys": primary_keys, "criteria": criteria})

        result = {
            "summary": "Create succeeded",
            "filled_data": filled_data,
            "criteria": criteria,
            "row_index": row_index,
            "row_snapshot": row_snapshot,
            "primary_keys": primary_keys,
        }
        self._emit_action_completed("CREATE", result, status="PASSED")
        return result

    def _click_create_button(self) -> None:
        finder = self.context.base_test.finder
        aliases = ["新增", "新建", "添加", "创建"]
        last_error: Exception | None = None
        for alias in aliases:
            try:
                button = finder.button(alias)
                button.click()
                return
            except Exception as exc:  # noqa: BLE001 - 尝试多个候选
                last_error = exc
                continue
        raise ActionFailedError(
            "未找到新增按钮",
            code="CREATE_BUTTON_NOT_FOUND",
            context={"aliases": aliases, "error": str(last_error) if last_error else ""},
            url=self.context.base_test.page.url,
        )

    def _fill_fields(self, dialog_root, fields: Sequence[FieldMeta]) -> Dict[str, Any]:
        filled: Dict[str, Any] = {}
        ordered = sorted(fields, key=lambda f: (not f.required, f.disabled, f.label))
        for field in ordered:
            if field.disabled:
                continue
            if field.control_type == ControlType.UPLOAD:
                self.context.add_warning("跳过上传字段", {"field": field.label})
                continue

            value = self._generate_value(field)
            try:
                actual = self.context.base_test.form_utils.fill(dialog_root, field.label, value, strict=False)
                filled[field.label] = actual
            except Exception as exc:  # noqa: BLE001 - 允许跳过复杂字段
                payload = build_error_payload(exc, default_code="FORM_FILL_FAILED")
                self.context.add_warning("字段填充失败，已跳过", {"field": field.label, "error": payload})
                continue

        return filled

    def _generate_value(self, field: FieldMeta) -> Any:
        if field.control_type in _INPUT_TYPES:
            return f"auto_{_ts()}"
        if field.control_type in _SELECT_TYPES:
            return "__AUTO_FIRST__"
        if field.control_type == ControlType.NUMBER_INPUT:
            return random.randint(1, 100)
        if field.control_type == ControlType.DATE_PICKER:
            return _now_date()
        if field.control_type == ControlType.SWITCH:
            return True
        return f"auto_{_ts()}"

    def _build_criteria(self, filled_data: Dict[str, Any]) -> Dict[str, str]:
        for key, value in filled_data.items():
            if self._matches_pattern(key):
                return {key: str(value)}
        first_key = next(iter(filled_data))
        return {first_key: str(filled_data[first_key])}

    def _find_created_row(self, criteria: Dict[str, str]) -> Tuple[int | None, Dict[str, Any]]:
        table = self.context.base_test.table_utils
        row_match = table.find_row(criteria, timeout_ms=6000)
        if row_match is None:
            row_match = table.find_row(criteria, contains=True, limit=50, timeout_ms=8000)
        if row_match is None:
            return None, {}
        row_index, row_snapshot = row_match
        rows = table.get_rows(limit=row_index + 1)
        if row_index < len(rows):
            row_snapshot = rows[row_index]
        return row_index, row_snapshot

    def _primary_keys_from_data(self, filled_data: Dict[str, Any], criteria: Dict[str, str]) -> List[Dict[str, str]]:
        keys: List[Dict[str, str]] = []
        for key, value in filled_data.items():
            if not value:
                continue
            if self._matches_pattern(key) or key in criteria:
                keys.append({"key": key, "value": str(value)})
            if len(keys) >= 3:
                break
        if not keys:
            for key, value in criteria.items():
                keys.append({"key": key, "value": str(value)})
        return keys[:3]

    @staticmethod
    def _matches_pattern(label: str) -> bool:
        lower = (label or "").lower()
        return any(pat.lower() in lower for pat in _KEY_PATTERNS)

    @staticmethod
    def _field_brief(field: FieldMeta) -> Dict[str, Any]:
        return {
            "label": field.label,
            "required": field.required,
            "control_type": field.control_type.value,
            "disabled": field.disabled,
        }


__all__ = ["CreateStage"]
