from __future__ import annotations

from typing import Any, Dict, List, Tuple

from utils.helpers import ActionFailedError
from utils.ui.asserts.table_asserts import normalize_table_value

from .base_stage import BaseStage

_KEY_PATTERNS = ["编码", "名称", "单号", "编号", "code", "name", "id"]


def _normalize_criteria(criteria: Dict[str, Any]) -> Dict[str, str]:
    return {k: str(v) for k, v in (criteria or {}).items() if v not in (None, "")}


def _matches_pattern(label: str) -> bool:
    lower = (label or "").lower()
    return any(token.lower() in lower for token in _KEY_PATTERNS)


def _is_non_empty_row(row: Dict[str, Any]) -> bool:
    return any(normalize_table_value(v) for v in (row or {}).values())


class DeleteStage(BaseStage):
    def __init__(self) -> None:
        super().__init__(name="delete", description="Delete a record")

    def _execute_impl(self) -> Dict[str, Any]:
        if not self._has_delete_capability():
            raise ActionFailedError(
                "页面不支持删除",
                code="CAPABILITY_MISSING",
                context={"action": "DELETE"},
                url=self.context.base_test.page.url,
            )

        row_index, target_row, criteria, used_create_criteria = self._select_target_row()

        self._emit_action_executing(
            "DELETE",
            summary="Execute delete",
            criteria=criteria,
            row_index=row_index,
            used_create_criteria=used_create_criteria,
        )

        mode = self._perform_delete(row_index)
        self._confirm_delete()
        self._wait_post_delete()
        self._verify_deleted(criteria)

        self.context.verification_data.update({"criteria": criteria})

        result = {
            "summary": "Delete succeeded",
            "criteria": criteria,
            "mode": mode,
            "deleted": True,
            "target_row": target_row,
        }
        self._emit_action_completed("DELETE", result, status="PASSED")
        return result

    # ---------------- capability & selection ----------------
    def _has_delete_capability(self) -> bool:
        capabilities = self.context.capabilities or {}
        if capabilities.get("delete") or capabilities.get("batch_delete"):
            return True

        page = self.context.base_test.page
        locator = page.locator("button:visible, .el-button:visible, .ant-btn:visible, a:visible, [role='button']:visible")
        texts = locator.all_text_contents() if locator.count() > 0 else []
        normalized = ["".join((t or "").split()) for t in texts]
        if any("删除" in text for text in normalized):
            return True
        return page.locator("[aria-label*='删除']:visible, [title*='删除']:visible").count() > 0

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
                "表格无数据，无法删除",
                code="TABLE_NO_DATA_FOR_DELETE",
                url=self.context.base_test.page.url,
            )

        for idx, row in enumerate(rows):
            if _is_non_empty_row(row):
                criteria = self._build_criteria_from_row(row)
                return idx, row, criteria, False

        raise ActionFailedError(
            "表格无有效数据，无法删除",
            code="TABLE_NO_DATA_FOR_DELETE",
            context={"rows_checked": len(rows)},
            url=self.context.base_test.page.url,
        )

    # ---------------- delete actions ----------------
    def _perform_delete(self, row_index: int) -> str:
        table = self.context.base_test.table_utils
        last_error: Exception | None = None

        if hasattr(table, "click_row_action"):
            try:
                table.click_row_action(row_index, "删除")
                return "row_action"
            except Exception as exc:  # noqa: BLE001 - 允许降级到批量删除
                last_error = exc

        row = self._row_locator(row_index)
        if row is not None and row.count() > 0:
            selectors = [
                "xpath=.//*[self::button or self::a or self::span][normalize-space()='删除' or .//span[normalize-space()='删除']]",
                "xpath=.//*[self::button or self::a or self::span][contains(normalize-space(),'删除') or .//span[contains(normalize-space(),'删除')]]",
                "[aria-label*='删除'], [title*='删除']",
            ]
            for selector in selectors:
                candidates = row.locator(selector)
                if candidates.count() == 0:
                    continue
                try:
                    candidates.first.click(timeout=3000)
                    return "row_action"
                except Exception as exc:  # noqa: BLE001
                    last_error = exc
                    continue

        if self.context.capabilities.get("batch_delete") or self._has_batch_delete_button():
            self._batch_delete(row_index)
            return "batch"

        raise ActionFailedError(
            "未找到删除入口",
            code="DELETE_BUTTON_NOT_FOUND",
            context={"row_index": row_index, "error": str(last_error) if last_error else ""},
            url=self.context.base_test.page.url,
        )

    def _batch_delete(self, row_index: int) -> None:
        table = self.context.base_test.table_utils
        if hasattr(table, "toggle_row_checkbox"):
            table.toggle_row_checkbox(row_index, checked=True)
        elif hasattr(table, "select_row_checkbox"):
            table.select_row_checkbox(row_index)
        else:
            raise ActionFailedError(
                "表格不支持勾选行，无法批量删除",
                code="ROW_CHECKBOX_NOT_FOUND",
                context={"row_index": row_index},
                url=self.context.base_test.page.url,
            )

        self._click_page_button(["批量删除", "批量移除", "删除"])

    def _has_batch_delete_button(self) -> bool:
        page = self.context.base_test.page
        return page.locator("button:has-text('批量删除'), .el-button:has-text('批量删除'), .ant-btn:has-text('批量删除')").count() > 0

    def _click_page_button(self, aliases: List[str]) -> None:
        finder = getattr(self.context.base_test, "finder", None)
        last_error: Exception | None = None
        for alias in aliases:
            if finder is not None:
                try:
                    finder.button(alias).click()
                    return
                except Exception as exc:  # noqa: BLE001
                    last_error = exc
            locator = self.context.base_test.page.locator(
                f"button:has-text('{alias}'), .el-button:has-text('{alias}'), .ant-btn:has-text('{alias}'), a:has-text('{alias}')"
            )
            if locator.count() == 0:
                continue
            try:
                locator.first.click(timeout=3000)
                return
            except Exception as exc:  # noqa: BLE001
                last_error = exc
                continue

        raise ActionFailedError(
            "未找到删除按钮",
            code="DELETE_BUTTON_NOT_FOUND",
            context={"aliases": aliases, "error": str(last_error) if last_error else ""},
            url=self.context.base_test.page.url,
        )

    def _row_locator(self, row_index: int):
        table = self.context.base_test.table_utils
        body_rows = getattr(table, "_body_rows", None)
        if callable(body_rows):
            return body_rows().nth(row_index)
        return self.context.base_test.page.locator("table tbody tr").nth(row_index)

    # ---------------- post delete ----------------
    def _confirm_delete(self) -> None:
        dialog_utils = self.context.base_test.dialog_utils
        for text in ["确定", "确认", "是"]:
            try:
                dialog_utils.confirm(text=text)
                return
            except Exception:
                continue

    def _wait_post_delete(self) -> None:
        base_test = self.context.base_test
        try:
            base_test.notification.wait_success(keyword="成功", timeout_ms=3000)
        except Exception:
            pass
        try:
            base_test.waiter.refresh_complete(timeout_ms=15000)
        except Exception:
            pass
        try:
            base_test.waiter.loading_gone(timeout_ms=8000)
        except Exception:
            pass

    def _verify_deleted(self, criteria: Dict[str, str]) -> None:
        table = self.context.base_test.table_utils
        if table.find_row(criteria, contains=True, limit=50, timeout_ms=5000) is not None:
            raise AssertionError(f"删除后仍存在: {criteria}")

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


__all__ = ["DeleteStage"]
