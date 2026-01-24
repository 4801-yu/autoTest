from __future__ import annotations

from typing import Any, Dict, List, Tuple

from utils.helpers import ActionFailedError, AssertionFailedError

from .base_stage import BaseStage

_KEY_PATTERNS = ["编码", "名称", "单号", "编号", "code", "name", "id"]


class DeleteStage(BaseStage):
    def __init__(self) -> None:
        super().__init__(name="delete", description="Delete a record")

    def _execute_impl(self) -> Dict[str, Any]:
        capabilities = self.context.capabilities
        if not (capabilities.get("delete") or capabilities.get("batch_delete")):
            raise ActionFailedError(
                "页面不支持删除",
                code="CAPABILITY_MISSING",
                context={"capabilities": capabilities},
                url=self.context.base_test.page.url,
            )

        criteria = self._resolve_criteria()
        row_index = self.context.base_test.table_utils.find_row(criteria, contains=True, limit=50)
        if row_index is None:
            raise ActionFailedError(
                "未找到可删除的目标行",
                code="DELETE_TARGET_NOT_FOUND",
                context={"criteria": criteria},
                url=self.context.base_test.page.url,
            )

        self._emit_action_executing("DELETE", summary="Execute delete", criteria=criteria, row_index=row_index)
        self._perform_delete(row_index)
        self._confirm_delete()
        self._wait_post_delete()

        if self.context.base_test.table_utils.find_row(criteria, contains=True, limit=50) is not None:
            raise AssertionFailedError(
                "删除后目标仍存在",
                code="DELETE_VERIFY_FAILED",
                context={"criteria": criteria},
                url=self.context.base_test.page.url,
            )

        self.context.verification_data.update({"criteria": criteria})

        result = {"summary": "Delete succeeded", "criteria": criteria, "row_index": row_index}
        self._emit_action_completed("DELETE", result, status="PASSED")
        return result

    def _resolve_criteria(self) -> Dict[str, str]:
        create_result = self.context.stage_results.get("create", {}).get("result", {})
        criteria = create_result.get("criteria") if isinstance(create_result, dict) else None
        if criteria:
            return {k: str(v) for k, v in criteria.items()}

        rows = self.context.base_test.table_utils.get_rows(limit=20)
        if not rows:
            raise ActionFailedError("表格无数据，无法删除", code="DELETE_NO_DATA", url=self.context.base_test.page.url)
        row = rows[0]
        for key, value in row.items():
            if value in (None, ""):
                continue
            if any(pat.lower() in key.lower() for pat in _KEY_PATTERNS):
                return {key: str(value)}
        first_key = next(iter(row))
        return {first_key: str(row[first_key])}

    def _perform_delete(self, row_index: int) -> None:
        table = self.context.base_test.table_utils
        try:
            table.click_row_action(row_index, "删除")
            return
        except Exception:
            pass

        if self.context.capabilities.get("batch_delete"):
            table.select_row_checkbox(row_index)
            aliases = ["批量删除", "批量移除", "删除"]
            finder = self.context.base_test.finder
            for alias in aliases:
                try:
                    finder.button(alias).click()
                    return
                except Exception:
                    continue

        raise ActionFailedError(
            "未找到删除入口",
            code="DELETE_BUTTON_NOT_FOUND",
            context={"row_index": row_index},
            url=self.context.base_test.page.url,
        )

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
            base_test.waiter.loading_gone(timeout_ms=8000)
        except Exception:
            pass
        try:
            base_test.waiter.refresh_complete(timeout_ms=15000)
        except Exception:
            pass


__all__ = ["DeleteStage"]
