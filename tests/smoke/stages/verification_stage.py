from __future__ import annotations

from typing import Any, Dict, Tuple

from config.test_config import test_config
from utils.helpers import AssertionFailedError
from utils.ui.asserts.table_asserts import normalize_table_value

from ..events.event_handlers import build_error_payload
from ..events.event_types import EventType
from .base_stage import BaseStage


class VerificationStage(BaseStage):
    def __init__(self) -> None:
        super().__init__(name="verification", description="Verify action result")

    def _execute_impl(self) -> Dict[str, Any]:
        action = self.context.action
        criteria = self._criteria()
        self._emit(EventType.VERIFICATION_STARTED, {"action": action, "criteria": criteria})
        budget_ms = test_config.WAIT.get("verification_budget_ms", 20000)

        try:
            if action == "CREATE":
                row_index, row_snapshot = self._assert_has_row(criteria, budget_ms=budget_ms)
                result = {
                    "summary": "Verification passed for CREATE",
                    "criteria": criteria,
                    "row_index": row_index,
                    "row_snapshot": row_snapshot,
                }
            elif action == "UPDATE":
                changes = self._expected_changes()
                row_index, row_snapshot = self._assert_has_row(criteria, budget_ms=budget_ms)
                visible_changes = {k: v for k, v in changes.items() if k in row_snapshot}
                if visible_changes:
                    self._assert_row_values(row_snapshot, visible_changes)
                result = {
                    "summary": "Verification passed for UPDATE",
                    "criteria": criteria,
                    "row_index": row_index,
                    "row_snapshot": row_snapshot,
                    "expected_changes": changes,
                    "visible_changes": visible_changes,
                }
            elif action == "DELETE":
                self._assert_row_not_exists(criteria, budget_ms=budget_ms)
                result = {"summary": "Verification passed for DELETE", "criteria": criteria}
            else:
                result = {"summary": f"No verification required for {action}", "criteria": criteria}
        except Exception as exc:  # noqa: BLE001 - 需要显式事件上报
            payload = build_error_payload(exc, default_code="VERIFICATION_FAILED")
            self._emit(EventType.VERIFICATION_FAILED, {"action": action, "criteria": criteria, "error": payload})
            raise

        self._emit(EventType.VERIFICATION_COMPLETED, {"action": action, **result})
        return result

    def _criteria(self) -> Dict[str, str]:
        criteria = self.context.verification_data.get("criteria") if self.context.verification_data else None
        if criteria:
            return {k: str(v) for k, v in criteria.items()}
        return {}

    def _expected_changes(self) -> Dict[str, Any]:
        changes = self.context.verification_data.get("expected_changes") if self.context.verification_data else None
        if changes:
            return dict(changes)
        update_result = self.context.stage_results.get("update", {}).get("result", {})
        return dict(update_result.get("changes_map") or update_result.get("changes") or {})

    def _assert_has_row(self, criteria: Dict[str, str], *, budget_ms: int) -> Tuple[int, Dict[str, Any]]:
        table = self.context.base_test.table_utils
        wait_cfg = test_config.WAIT

        def _row_exists() -> bool:
            return table.find_row(criteria, contains=True, limit=wait_cfg.get("find_row_limit", 20), timeout_ms=0) is not None

        ok = self.context.base_test.waiter.wait_with_budget(
            budget_ms,
            checks=[("row_exists", _row_exists, {"criteria": criteria})],
            poll_ms=200,
            fast_ms=wait_cfg.get("fast_timeout_ms", 1500),
            reason="验证目标行存在",
            name="wait.verify.row_exists",
            detail={"criteria": criteria},
        )
        if not ok:
            preview = table.get_rows(limit=5)
            raise AssertionFailedError(
                "表格未找到目标行",
                code="VERIFY_ROW_NOT_FOUND",
                context={"criteria": criteria, "rows_preview": preview[:5]},
                url=self.context.base_test.page.url,
            )

        row_match = table.find_row(
            criteria,
            contains=True,
            limit=wait_cfg.get("find_row_limit", 20),
            timeout_ms=0,
        )
        row_index, row_snapshot = row_match if row_match is not None else (0, {})
        rows = table.get_rows(limit=row_index + 1)
        if row_index < len(rows):
            row_snapshot = rows[row_index]
        return row_index, row_snapshot

    def _assert_row_values(self, row: Dict[str, Any], expected: Dict[str, Any]) -> None:
        mismatches: Dict[str, Dict[str, str]] = {}
        for key, value in expected.items():
            exp = normalize_table_value(value)
            act = normalize_table_value(row.get(key, ""))
            if exp and exp not in act:
                mismatches[key] = {"expected_contains": exp, "actual": act}
        if mismatches:
            raise AssertionFailedError(
                "表格值校验失败",
                code="VERIFY_ROW_VALUE_FAILED",
                context={"mismatches": mismatches, "row": row},
                url=self.context.base_test.page.url,
            )

    def _assert_row_not_exists(self, criteria: Dict[str, str], *, budget_ms: int) -> None:
        table = self.context.base_test.table_utils
        wait_cfg = test_config.WAIT

        def _row_absent() -> bool:
            return table.find_row(criteria, contains=True, limit=wait_cfg.get("find_row_limit", 20), timeout_ms=0) is None

        ok = self.context.base_test.waiter.wait_with_budget(
            budget_ms,
            checks=[("row_absent", _row_absent, {"criteria": criteria})],
            poll_ms=200,
            fast_ms=wait_cfg.get("fast_timeout_ms", 1500),
            reason="验证目标行不存在",
            name="wait.verify.row_absent",
            detail={"criteria": criteria},
        )
        if not ok:
            preview = table.get_rows(limit=5)
            raise AssertionFailedError(
                "表格仍存在目标行",
                code="VERIFY_ROW_STILL_EXISTS",
                context={"criteria": criteria, "rows_preview": preview[:5]},
                url=self.context.base_test.page.url,
            )


__all__ = ["VerificationStage"]
