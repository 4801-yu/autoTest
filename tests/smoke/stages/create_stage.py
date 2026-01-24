from __future__ import annotations

from typing import Any, Dict, List

from utils.helpers import ActionFailedError
from utils.ui.form_utils import ControlType, FieldMeta

from tests.smoke.events.event_handlers import STATUS_PASS

from .base_stage import BaseStage
from .helpers import build_criteria, now_token, to_field_items, value_for_field


CREATE_BUTTON_CANDIDATES = ("新增", "创建", "新建", "添加", "Add", "Create")


class CreateStage(BaseStage):
    name = "create"
    description = "Create a new record via dialog"

    def _execute_impl(self) -> Dict[str, Any]:
        assert self.context is not None
        base_test = self.context.base_test
        capabilities = self.context.capabilities or {}

        if capabilities.get("create") is False:
            raise ActionFailedError(
                "Create capability missing",
                code="CAPABILITY_MISSING",
                context={"capabilities": capabilities},
                url=base_test.page.url,
            )

        button = self._find_create_button(base_test)
        self._emit_action_executing("CREATE", button_text=button.inner_text().strip())
        button.click()

        dialog_root = base_test.dialog_utils.current_root()
        if dialog_root is None:
            raise ActionFailedError(
                "Dialog root not found after clicking create",
                code="DIALOG_NOT_FOUND",
                context={},
                url=base_test.page.url,
            )

        fields = base_test.form_utils.extract_fields(dialog_root)
        self._emit_fields_extracted("form", to_field_items(fields))

        filled_data, warnings = self._fill_dialog(base_test, dialog_root, fields)
        if not filled_data:
            raise ActionFailedError(
                "No fillable fields were found",
                code="FORM_FILL_EMPTY",
                context={"field_count": len(fields)},
                url=base_test.page.url,
            )

        if warnings:
            for warning in warnings:
                self.context.add_warning(warning, context={"stage": self.name})

        self._emit_data_generated(filled_data)

        ok, message = base_test.submit_dialog(wait_refresh=True)
        if not ok:
            raise ActionFailedError(
                f"Dialog submit failed: {message}",
                code="SUBMIT_FAILED",
                context={"message": message},
                url=base_test.page.url,
            )

        criteria, primary_keys = build_criteria(filled_data)
        row_index = base_test.table_utils.find_row(criteria, contains=True, limit=120)
        if row_index is None:
            raise ActionFailedError(
                "Created row not found in table",
                code="ROW_NOT_FOUND",
                context={"criteria": criteria},
                url=base_test.page.url,
            )

        try:
            row_snapshot = base_test.table_utils.get_row(row_index, limit=150)
        except Exception as exc:
            row_snapshot = {}
            self.context.add_warning("Failed to capture row snapshot", context={"error": str(exc)})

        result = {
            "filled_data": filled_data,
            "criteria": criteria,
            "primary_keys": primary_keys,
            "row_index": row_index,
            "row_snapshot": row_snapshot,
            "warnings": warnings,
            "summary": f"Created row index={row_index}",
        }

        self.context.set_generated_data(
            {
                "create_filled_data": filled_data,
                "criteria": criteria,
                "primary_keys": primary_keys,
                "row_snapshot": row_snapshot,
            }
        )

        self._emit_action_completed("CREATE", result=result, status=STATUS_PASS)
        return result

    def _find_create_button(self, base_test):
        for label in CREATE_BUTTON_CANDIDATES:
            try:
                button = base_test.finder.button(label)
                if button.is_visible():
                    return button
            except Exception:
                continue
        raise ActionFailedError(
            "Create button not found",
            code="CREATE_BUTTON_NOT_FOUND",
            context={"candidates": list(CREATE_BUTTON_CANDIDATES)},
            url=base_test.page.url,
        )

    def _fill_dialog(self, base_test, dialog_root, fields: List[FieldMeta]) -> tuple[Dict[str, Any], List[str]]:
        token = now_token()
        ordered = sorted(fields, key=lambda f: (not f.required, f.disabled))
        filled: Dict[str, Any] = {}
        warnings: List[str] = []

        for field in ordered:
            if field.disabled:
                continue
            if field.control_type == ControlType.UPLOAD:
                warnings.append(f"Skipped upload field: {field.label}")
                continue

            value = value_for_field(field, seed=token)
            try:
                actual = base_test.form_utils.fill(dialog_root, field.label, value, strict=False)
                filled[field.label] = actual
            except Exception as exc:
                warnings.append(f"Failed to fill field '{field.label}': {exc}")

        return filled, warnings
